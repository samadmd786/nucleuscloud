import uuid
import time
import json
import boto3
from botocore.client import Config
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
import os

from flask import abort, flash, redirect, render_template, request, session, url_for

from app import app, db
from decorators import authenticated, is_premium
from auth import get_profile


def get_s3_client():
    return boto3.client(
        "s3",
        region_name=app.config["AWS_REGION_NAME"],
        config=Config(signature_version="s3v4"),
    )


def get_dynamo_client():
    return boto3.client("dynamodb", region_name=app.config["AWS_REGION_NAME"])


def get_sns_client():
    return boto3.client("sns", region_name=app.config["AWS_REGION_NAME"])


def generate_download_url(bucket, key):
    s3 = get_s3_client()
    try:
        return s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=app.config["AWS_SIGNED_REQUEST_EXPIRATION"],
        )
    except ClientError as e:
        app.logger.error(f"Error generating download URL for {key}: {e}")
        return None


def epoch_to_local(timestamp):
    os.environ['TZ'] = app.config["TIMEZONE"]
    time.tzset()
    local_time = time.localtime(int(timestamp))
    return time.strftime(app.config["TIMESTAMP_FORMAT"], local_time)


def fetch_job(job_id, user_id):
    """Fetches a job record and verifies ownership."""
    dynamodb = get_dynamo_client()
    table_name = app.config["DYNAMODB_JOBS_TABLE"]

    try:
        response = dynamodb.get_item(
            TableName=table_name,
            Key={"job_id": {"S": job_id}}
        )
        job = response.get("Item")
    except ClientError as e:
        app.logger.error(f"Unable to retrieve job: {e}")
        abort(500)

    if not job:
        abort(404)

    if job["user_id"]["S"] != user_id:
        abort(403)

    return job


@app.route("/submit", methods=["GET"])
@authenticated
def submit():
    s3 = get_s3_client()

    bucket_name = app.config["AWS_S3_INPUTS_BUCKET"]
    user_id = session.get("primary_identity")

    key_name = (
        app.config["AWS_S3_KEY_PREFIX"]
        + user_id
        + "/"
        + str(uuid.uuid4())
        + "~${filename}"
    )

    redirect_url = str(request.url) + "/job"

    encryption = app.config["AWS_S3_ENCRYPTION"]
    acl = app.config["AWS_S3_ACL"]
    fields = {
        "success_action_redirect": redirect_url,
        "x-amz-server-side-encryption": encryption,
        "acl": acl,
        "csrf_token": app.config["SECRET_KEY"],
    }
    conditions = [
        ["starts-with", "$success_action_redirect", redirect_url],
        {"x-amz-server-side-encryption": encryption},
        {"acl": acl},
        ["starts-with", "$csrf_token", ""],
    ]

    try:
        presigned_post = s3.generate_presigned_post(
            Bucket=bucket_name,
            Key=key_name,
            Fields=fields,
            Conditions=conditions,
            ExpiresIn=app.config["AWS_SIGNED_REQUEST_EXPIRATION"],
        )
    except ClientError as e:
        app.logger.error(f"Unable to generate upload URL: {e}")
        return abort(500)

    return render_template("submit.html", s3_post=presigned_post, role=session.get("role"))


@app.route("/submit/job", methods=["GET"])
@authenticated
def create_job_request():
    user_id = session["primary_identity"]

    dynamodb = get_dynamo_client()
    sns = get_sns_client()

    bucket_name = request.args.get("bucket")
    s3_key = request.args.get("key")

    if not bucket_name or not s3_key:
        app.logger.error("Missing bucket or key parameters")
        return redirect(url_for("submit"))

    expected_prefix = f"{app.config['AWS_S3_KEY_PREFIX']}{user_id}/"
    if not s3_key.startswith(expected_prefix):
        app.logger.warning(f"User {user_id} attempted unauthorized key access: {s3_key}")
        return abort(403)

    input_file_name = s3_key.split('~')[-1]
    path_part = s3_key.split('~')[0]
    job_id = path_part.split('/')[-1]

    try:
        dynamodb.put_item(
            TableName=app.config["DYNAMODB_JOBS_TABLE"],
            Item={
                'job_id': {'S': job_id},
                'user_id': {'S': user_id},
                'input_file_name': {'S': input_file_name},
                's3_inputs_bucket': {'S': bucket_name},
                's3_key_input_file': {'S': s3_key},
                'submit_time': {'N': str(int(time.time()))},
                'job_status': {'S': 'PENDING'}
            }
        )
    except ClientError as e:
        app.logger.error(f"Unable to persist job record: {e}")
        return abort(500)

    data = {
        'job_id': job_id,
        'user_id': user_id,
        'input_file_name': input_file_name,
        's3_inputs_bucket': bucket_name,
        's3_key_input_file': request.args.get('key'),
    }

    try:
        sns.publish(
            TopicArn=app.config["AWS_SNS_JOB_REQUEST_TOPIC"],
            Message=json.dumps(data)
        )
    except ClientError as e:
        app.logger.error(f"Unable to queue job: {e}")
        return abort(500)

    return render_template("submit_confirm.html", job_id=job_id)


@app.route("/jobs", methods=["GET"])
@authenticated
def jobs_list():
    table_name = app.config["DYNAMODB_JOBS_TABLE"]
    user_id = session["primary_identity"]

    dynamodb = get_dynamo_client()
    paginator = dynamodb.get_paginator("query")

    item_iterator = paginator.paginate(
        TableName=table_name,
        IndexName="time_sorted",
        KeyConditionExpression="user_id = :user_id",
        ExpressionAttributeValues={":user_id": {"S": user_id}}
    )

    all_jobs = []
    for page in item_iterator:
        all_jobs.extend(page["Items"])

    for job in all_jobs:
        job["submit_time"] = epoch_to_local(job["submit_time"]["N"])

    return render_template("jobs.html", jobs=all_jobs)


@app.route("/jobs/<id>", methods=["GET"])
@authenticated
def job_details(id):
    user_id = session["primary_identity"]
    job = fetch_job(id, user_id)

    if job["job_status"]["S"] == "COMPLETED":

        if "results_file_archive_id" in job:
            job["is_archived"] = True
        else:
            job["is_archived"] = False

        if "restore_status" in job:
            if job["restore_status"]["S"] == "restoring":
                job["is_restoring"] = True
                job["restore_tier"] = job.get("restore_tier", {}).get("S", "Expedited")
            else:
                job["is_restoring"] = False

        job["s3_key_result_file"] = generate_download_url(
            job["s3_results_bucket"]["S"],
            job["s3_key_result_file"]["S"]
        )
        job["complete_time"] = epoch_to_local(job["complete_time"]["N"])

    job["submit_time"] = epoch_to_local(job["submit_time"]["N"])
    job["input_file_url"] = generate_download_url(
        job["s3_inputs_bucket"]["S"],
        job["s3_key_input_file"]["S"]
    )

    return render_template("job_details.html", job=job)


@app.route("/jobs/<id>/log", methods=["GET"])
@authenticated
def job_log(id):
    user_id = session["primary_identity"]
    job = fetch_job(id, user_id)

    s3 = get_s3_client()

    try:
        response = s3.get_object(
            Bucket=job["s3_results_bucket"]["S"],
            Key=job["s3_key_log_file"]["S"]
        )
        text_content = response['Body'].read().decode('utf-8')
    except ClientError as e:
        app.logger.error(f"Error reading log file: {e}")
        return abort(500)

    return render_template("view_log.html", job_id=id, text_content=text_content)


import stripe
from auth import update_profile


@app.route("/upgrade", methods=["GET", "POST"])
def upgrade():
    if request.method == "GET":
        return render_template("upgrade.html", STRIPE_PUBLIC_API_KEY=app.config["STRIPE_PUBLIC_KEY"])

    elif request.method == "POST":
        stripe_token = request.form.get('stripe_token')
        name = session['name']
        email = session['email']

        stripe.api_key = app.config["STRIPE_SECRET_KEY"]
        try:
            customer = stripe.Customer.create(name=name, email=email, card=stripe_token)
            customer_id = customer.id

            stripe.Subscription.create(
                customer=customer_id,
                items=[{"price": app.config["STRIPE_PRICE_ID"]}],
            )
        except stripe.error.InvalidRequestError as e:
            print(f"Error creating subscription: {e}")
            return abort(500)
        except (stripe.error.CardError, Exception):
            return abort(500)

        update_profile(identity_id=session["primary_identity"], role="pro_user")
        session['role'] = 'pro_user'

        sns = get_sns_client()
        restore_message = {
            "user_id": session["primary_identity"],
            "email": session["email"]
        }
        try:
            sns.publish(
                TopicArn=app.config['AWS_SNS_JOB_THAW'],
                Message=json.dumps(restore_message)
            )
        except ClientError as e:
            print(f"Error publishing restore message: {e}")
            return abort(500)

        return render_template("upgrade_confirm.html", stripe_id=customer_id)


@app.route("/make-me-pro", methods=["GET"])
@authenticated
def make_me_pro():
    update_profile(identity_id=session["primary_identity"], role="pro_user")
    return redirect(url_for("profile"))


@app.route("/downgrade", methods=["GET"])
@authenticated
def downgrade():
    update_profile(identity_id=session["primary_identity"], role="basic_user")
    return redirect(url_for("profile"))


@app.route("/", methods=["GET"])
def home():
    return render_template("home.html"), 200


@app.route("/login", methods=["GET"])
def login():
    app.logger.info(f"Login attempted from IP {request.remote_addr}")
    if request.args.get("next"):
        session["next"] = request.args.get("next")
    return redirect(url_for("authcallback"))


@app.errorhandler(404)
def page_not_found(e):
    return (
        render_template(
            "error.html",
            title="Page not found",
            alert_level="warning",
            message="The page you tried to reach does not exist. Please check the URL and try again.",
        ),
        404,
    )


@app.errorhandler(403)
def forbidden(e):
    return (
        render_template(
            "error.html",
            title="Not authorized",
            alert_level="danger",
            message="You are not authorized to access this page.",
        ),
        403,
    )


@app.errorhandler(405)
def not_allowed(e):
    return (
        render_template(
            "error.html",
            title="Not allowed",
            alert_level="warning",
            message="This operation is not permitted.",
        ),
        405,
    )


@app.errorhandler(500)
def internal_error(error):
    return (
        render_template(
            "error.html",
            title="Server error",
            alert_level="danger",
            message="The server encountered an error and could not process your request.",
        ),
        500,
    )


from flask_wtf.csrf import CSRFError


@app.errorhandler(CSRFError)
def csrf_error(error):
    return (
        render_template(
            "error.html",
            title="CSRF error",
            alert_level="danger",
            message=f"Cross-Site Request Forgery error detected: {error.description}",
        ),
        400,
    )

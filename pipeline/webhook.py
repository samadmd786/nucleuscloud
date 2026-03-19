# webhook.py
#
# Runs as a web server that can be called by SNS to process jobs
# Run using: python webhook.py

import json
import boto3
import requests
from flask import Flask, jsonify, request
from botocore.exceptions import ClientError
import os
import subprocess

app = Flask(__name__)
app.url_map.strict_slashes = False

environment = "webhook_config.Config"
app.config.from_object(environment)


@app.route("/", methods=["GET"])
def analyzer_webhook():
    return ("Analyzer webhook; POST job to /process-job-request"), 200


@app.route("/process-job-request", methods=["POST"])
def analyze():
    s3 = boto3.client("s3", region_name=app.config["AWS_REGION_NAME"])
    dynamodb = boto3.client("dynamodb", region_name=app.config["AWS_REGION_NAME"])

    message_type = request.headers.get('x-amz-sns-message-type')

    if message_type == "SubscriptionConfirmation":
        message_data = request.get_json(force=True)
        subscribe_url =  message_data['SubscribeURL']
        try:
            requests.get(subscribe_url)
        except requests.exceptions.RequestException as e:
            print(f"Request exception: {e}")

    elif message_type == "Notification":
        message_data = request.get_json(force=True)
        msg_content = json.loads(message_data['Message'])
        job_id = msg_content['job_id']
        bucket_name = msg_content['s3_inputs_bucket']
        BASE_DATA_DIR = app.config['ANALYZER_JOBS_DIR']
        runPath = os.path.join(app.config['ANALYZER_BASE_DIR'], "execute.py")
        table_name = app.config['AWS_DYNAMODB_JOBS_TABLE']
        key = msg_content['s3_key_input_file']
        input_file_name = msg_content['input_file_name']
        input_file = key.replace("/", "-")

        if not bucket_name or not key:
            return jsonify({"code": 400, "error": "Missing bucket or key parameters"}), 400

        unique_filename = f"{job_id}~{input_file_name}"
        try:
            job_dir = os.path.join(BASE_DATA_DIR, job_id)
            os.makedirs(job_dir, exist_ok=True)
            dest_path = os.path.join(job_dir, unique_filename)
        except OSError as e:
            print(f"Failed to create job directory: {str(e)}")
            return jsonify({"code": 500, "error": f"Directory creation failed {e}"}), 500
        except Exception as e:
            print(f"Failed to create job directory: {str(e)}")
            return jsonify({"code": 500, "error": f"Directory creation failed {e}"}), 500

        try:
            s3.download_file(bucket_name, key, dest_path)
        except ClientError as e:
            return jsonify({"code": 500, "error": f"Directory download failed: {e}"}), 500

        try:
            subprocess.Popen(["python3", runPath, dest_path, key, job_id])
        except OSError as e:
            print(f"Error: {str(e)}")
            return jsonify({"code": 500, "error": f"Cannot run analyzer: {e}"}), 500

        try:
            dynamodb.update_item(
                TableName=table_name,
                Key={'job_id': {'S': job_id}},
                UpdateExpression="SET job_status = :new_status",
                ConditionExpression="job_status = :expected_status",
                ExpressionAttributeValues={
                    ':new_status': {'S': 'RUNNING'},
                    ':expected_status': {'S': 'PENDING'}
                }
            )
        except ClientError as e:
            if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
                print(f"Error: {str(e)}")
                return jsonify({"code": 500, "error": "Cannot update database"}), 500

        response = {
            "code": 201,
            "status": "success",
            "data": {
                "job_id": job_id,
                "input_file": input_file
            }
        }

        print(response)

    return (
        jsonify(
            {
                "code": 201,
                "message": "Job request processed."
            }
        ),
        201,
    )

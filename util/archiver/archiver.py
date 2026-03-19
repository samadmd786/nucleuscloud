import boto3
import json
import requests
import sys
import time
import os
from botocore.exceptions import ClientError
from flask import Flask, request
import tempfile
import shutil

sys.path.insert(1, os.path.realpath(os.path.pardir))
import helpers

app = Flask(__name__)
app.url_map.strict_slashes = False

environment = "archiver_config.Config"
app.config.from_object(environment)


@app.route("/", methods=["GET"])
def home():
    return "NucleusCloud Archiver: POST to /sync to trigger archival."


@app.route("/sync", methods=["POST"])
def sync_to_cold_storage():
    sqs = boto3.client('sqs', region_name=app.config['AWS_REGION_NAME'])
    glacier = boto3.client('glacier', region_name=app.config['AWS_REGION_NAME'])
    s3 = boto3.client('s3', region_name=app.config['AWS_REGION_NAME'])
    dynamodb = boto3.client('dynamodb', region_name=app.config['AWS_REGION_NAME'])

    message_type = request.headers.get('x-amz-sns-message-type')

    if message_type == "SubscriptionConfirmation":
        message_data = request.get_json(force=True)
        subscribe_url = message_data['SubscribeURL']
        try:
            requests.get(subscribe_url)
        except requests.exceptions.RequestException as e:
            print(f"Subscription confirmation failed: {str(e)}")

    elif message_type == "Notification":
        message_data = request.get_json(force=True)
        msg_content = json.loads(message_data['Message'])

        try:
            response = sqs.receive_message(
                QueueUrl=app.config['SQS_ARCHIVE_QUEUE_URL'],
                WaitTimeSeconds=app.config['WAIT_TIME'],
                MaxNumberOfMessages=int(app.config['MAX_MESSAGES']),
            )
        except ClientError as e:
            return f"Error receiving messages: {str(e)}", 500
        except Exception as e:
            return f"Error receiving messages: {str(e)}", 500

        messages = response.get('Messages', [])
        for message in messages:
            try:
                body = json.loads(message['Body'])
                job_data = json.loads(body['Message'])
                job_id = job_data['job_id']
                user_id = job_data['user_id']
                result_key = job_data['res_key']
                receipt_handle = message['ReceiptHandle']
            except Exception as e:
                print(f"Error extracting message data: {str(e)}")
                continue

            profile = helpers.get_user_profile(id=user_id)
            user_role = profile[4]
            if user_role == "basic_user":
                print(f"Basic tier user — syncing job {job_id} to cold storage...")
                try:
                    s3_response = s3.get_object(Bucket=app.config['S3_OUTPUT_BUCKET'], Key=result_key)

                    with tempfile.TemporaryFile() as temp_file:
                        shutil.copyfileobj(s3_response['Body'], temp_file)
                        temp_file.seek(0)

                        glacier_response = glacier.upload_archive(
                            vaultName=app.config['GLACIER_VAULT'],
                            archiveDescription=f"Cold storage for job {job_id}",
                            body=temp_file
                        )

                    archive_id = glacier_response['archiveId']
                    print(f"Successfully synced to cold storage")

                    s3.delete_object(Bucket=app.config['S3_OUTPUT_BUCKET'], Key=result_key)
                    print(f"Removed from hot storage.")

                except ClientError as e:
                    if 'NoSuchKey' in str(e):
                        print(f"File {result_key} already archived. Removing duplicate message.")
                        try:
                            sqs.delete_message(
                                QueueUrl=app.config['SQS_ARCHIVE_QUEUE_URL'],
                                ReceiptHandle=receipt_handle
                            )
                        except ClientError as e:
                            print(f"Error deleting duplicate message: {str(e)}")
                        continue

                    print(f"Error syncing to cold storage: {str(e)}")
                    continue

                try:
                    dynamodb.update_item(
                        TableName=app.config['DYNAMODB_JOBS_TABLE'],
                        Key={'job_id': {'S': job_id}},
                        UpdateExpression="SET results_file_archive_id = :val",
                        ExpressionAttributeValues={':val': {'S': archive_id}}
                    )
                    print(f"Updated job record with archive ID")
                except ClientError as e:
                    print(f"Error updating job record: {str(e)}")

            else:
                print(f"Pro tier user — skipping cold storage for job {job_id}")

            try:
                sqs.delete_message(
                    QueueUrl=app.config['SQS_ARCHIVE_QUEUE_URL'],
                    ReceiptHandle=receipt_handle
                )
            except ClientError as e:
                print(f"Error deleting message: {str(e)}")

    return "Sync complete", 200
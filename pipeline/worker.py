import boto3
import json
import os
import subprocess
from botocore.exceptions import ClientError
from botocore.config import Config
import configparser


config = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
config.read('pipeline_config.ini')

sqs_queue_url = config['sqs']['sqs_queue_url']
table_name = config['app']['JobsTable']
region = config['aws']['AwsRegionName']
BASE_DATA_DIR = config['pipeline']['JobDataDir']
run_path = config['pipeline']['RunPath']

s3 = boto3.client('s3', region_name=region, config=Config(signature_version='s3v4'))
dynamodb = boto3.client('dynamodb', region_name=region)
sqs = boto3.client('sqs', region_name=region)

print("Worker started, polling for jobs...")

while True:
    try:
        response = sqs.receive_message(
            QueueUrl=sqs_queue_url,
            WaitTimeSeconds=int(config['sqs']['WaitTime']),
            MaxNumberOfMessages=int(config['sqs']['MaxMessages']),
        )
    except ClientError as e:
        print(f"Error receiving messages: {e}")
        continue
    except Exception as e:
        print(f"Error receiving messages: {e}")
        continue

    if 'Messages' in response:
        for message in response['Messages']:
            body = json.loads(message['Body'])
            msg_content = json.loads(body['Message'])
            receipt_handle = message['ReceiptHandle']
            job_id = msg_content['job_id']
            bucket_name = msg_content['s3_inputs_bucket']
            key = msg_content['s3_key_input_file']
            input_file_name = msg_content['input_file_name']

            input_file = key.replace("/", "-")

            if not bucket_name or not key:
                print(f"Error: Missing bucket or key")
                continue

            unique_filename = job_id + "-" + key
            unique_filename = unique_filename.replace("/", "-")
            try:
                job_dir = os.path.join(BASE_DATA_DIR, job_id)
                os.makedirs(job_dir, exist_ok=True)
                dest_path = os.path.join(job_dir, unique_filename)
            except OSError as e:
                print(f"Failed to create job directory: {str(e)}")
                continue
            except Exception as e:
                print(f"Failed to create job directory: {str(e)}")
                continue

            try:
                s3.download_file(bucket_name, key, dest_path)
            except ClientError as e:
                print(f"Error downloading input file: {str(e)}")
                continue

            try:
                subprocess.Popen(["python3", run_path, dest_path, key, job_id])
            except OSError as e:
                print(f"Error spawning process: {str(e)}")
                continue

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
                    print(f"Job {job_id} status already updated: {str(e)}")

            result = {
                "code": 201,
                "status": "success",
                "data": {
                    "job_id": job_id,
                    "input_file": input_file
                }
            }

            print(result)
            try:
                sqs.delete_message(
                    QueueUrl=sqs_queue_url,
                    ReceiptHandle=receipt_handle
                )
            except ClientError as e:
                print(f"Failed to delete message from queue: {str(e)}")

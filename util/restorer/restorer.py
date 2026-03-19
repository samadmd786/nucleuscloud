import boto3
import json
import os
from botocore.exceptions import ClientError

# Configure from environment variables — no hardcoded values
DYNAMODB_TABLE = os.environ.get("JOBS_TABLE", "YOUR_JOBS_TABLE")
REGION = os.environ.get("AWS_REGION_NAME", "us-east-1")
VAULT_NAME = os.environ.get("GLACIER_VAULT", "YOUR_GLACIER_VAULT")

dynamodb = boto3.client('dynamodb', region_name=REGION)
glacier = boto3.client('glacier', region_name=REGION)
s3 = boto3.client('s3', region_name=REGION)


def lambda_handler(event, context):

    try:
        sns_message = event['Records'][0]['Sns']['Message']
        glacier_message = json.loads(sns_message)

        glacier_job_id = glacier_message.get('JobId')
        archive_id = glacier_message.get('ArchiveId')
        status_code = glacier_message.get('StatusCode')
        job_id = glacier_message.get('JobDescription')

        if status_code != "Succeeded":
            print("Cold storage retrieval did not succeed. Exiting.")
            return

        print(f"Retrieval job ID: {glacier_job_id}, archive: {archive_id}, status: {status_code}")

    except ClientError as e:
        print(f"Failed to parse SNS event: {e}")
        return

    try:
        response = dynamodb.get_item(
            TableName=DYNAMODB_TABLE,
            Key={'job_id': {'S': job_id}}
        )

        db_item = response.get('Item')
        if not db_item:
            print("No matching job record found.")
            return

    except ClientError as e:
        print(f"Error fetching job record: {e}")
        return

    s3_bucket = db_item['s3_results_bucket']['S']
    s3_key = db_item['s3_key_result_file']['S']

    try:
        glacier_output = glacier.get_job_output(
            accountId='-',
            vaultName=VAULT_NAME,
            jobId=glacier_job_id
        )
        file_bytes = glacier_output['body'].read()

    except ClientError as e:
        print(f"Error reading from cold storage: {e}")
        return

    try:
        s3.put_object(
            Bucket=s3_bucket,
            Key=s3_key,
            Body=file_bytes
        )
        print(f"Restored to s3://{s3_bucket}/{s3_key}")
    except ClientError as e:
        print(f"Error writing to S3: {e}")
        return

    try:
        dynamodb.update_item(
            TableName=DYNAMODB_TABLE,
            Key={'job_id': {'S': job_id}},
            UpdateExpression="REMOVE results_file_archive_id, restore_status, restore_tier"
        )
    except ClientError as e:
        print(f"Error updating job record: {e}")

    try:
        glacier.delete_archive(
            accountId='-',
            vaultName=VAULT_NAME,
            archiveId=archive_id
        )
        print("Cold storage archive deleted. Restore complete.")
    except ClientError as e:
        print(f"Error deleting archive: {e}")
import boto3
import json
import os
import sys
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

sys.path.insert(1, os.path.realpath(os.path.pardir))
import helpers

from configparser import ConfigParser, ExtendedInterpolation

config = ConfigParser(os.environ, interpolation=ExtendedInterpolation())
config.read("../util_config.ini")
config.read("retriever_config.ini")


def process_retrieval_queue(sqs=None, dynamodb=None, glacier=None):
    table = dynamodb.Table(config['app']['JobsTable'])
    queue_url = config['sqs']['retrieval_queue_url']
    vault_name = config['glacier']['VaultName']

    try:
        response = sqs.receive_message(
            QueueUrl=queue_url,
            WaitTimeSeconds=int(config['sqs']['WaitTime']),
            MaxNumberOfMessages=int(config['sqs']['MaxMessages']),
        )
    except ClientError as e:
        print(f"Error receiving messages: {e}")
        return
    except Exception as e:
        print(f"Error receiving messages: {e}")
        return

    if 'Messages' not in response:
        return

    for message in response['Messages']:
        body = json.loads(message['Body'])
        msg_content = json.loads(body['Message'])
        user_id = msg_content['user_id']
        receipt_handle = message['ReceiptHandle']

        try:
            db_response = table.query(
                IndexName='time_sorted',
                KeyConditionExpression=Key('user_id').eq(user_id)
            )
            user_jobs = db_response.get('Items', [])
        except ClientError as e:
            print(f"Error querying jobs for user {user_id}: {e}")
            return

        for job in user_jobs:
            job_id = job['job_id']
            archive_id = job.get('results_file_archive_id')

            if not archive_id:
                continue

            job_params = {
                'Type': 'archive-retrieval',
                'ArchiveId': archive_id,
                'Tier': 'Expedited',
                'SNSTopic': config['sns']['restore_topic_arn'],
                'Description': job_id
            }

            try:
                glacier.initiate_job(
                    accountId='-',
                    vaultName=vault_name,
                    jobParameters=job_params
                )

                table.update_item(
                    Key={'job_id': job_id},
                    UpdateExpression="SET restore_status = :status, restore_tier = :tier",
                    ExpressionAttributeValues={
                        ':status': 'restoring',
                        ':tier': 'Expedited'
                    }
                )
                print(f"Job {job_id}: expedited retrieval initiated")

            except ClientError as e:
                error_code = e.response['Error']['Code']
                print(f"Expedited retrieval unavailable ({error_code}), falling back to Standard")

                job_params['Tier'] = 'Standard'
                try:
                    glacier.initiate_job(
                        accountId='-',
                        vaultName=vault_name,
                        jobParameters=job_params
                    )

                    table.update_item(
                        Key={'job_id': job_id},
                        UpdateExpression="SET restore_status = :status, restore_tier = :tier",
                        ExpressionAttributeValues={
                            ':status': 'restoring',
                            ':tier': 'Standard'
                        }
                    )
                    print(f"Job {job_id}: standard retrieval initiated")

                except ClientError as e:
                    print(f"Standard retrieval also failed ({e.response['Error']['Code']}): {e}")
                    return

        try:
            sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=receipt_handle
            )
        except ClientError as e:
            print(f"Failed to delete message: {str(e)}")


def main():
    sqs = boto3.client("sqs", region_name=config["aws"]["AwsRegionName"])
    dynamodb = boto3.resource("dynamodb", region_name=config["aws"]["AwsRegionName"])
    glacier = boto3.client("glacier", region_name=config["aws"]["AwsRegionName"])
    print("Retrieval worker started...")
    while True:
        process_retrieval_queue(sqs, dynamodb, glacier)


if __name__ == "__main__":
    main()

import boto3
import json
import os
import sys
import time
from botocore.exceptions import ClientError

sys.path.insert(1, os.path.realpath(os.path.pardir))
import helpers

from configparser import ConfigParser, ExtendedInterpolation

config = ConfigParser(os.environ, interpolation=ExtendedInterpolation())
config.read("../util_config.ini")
config.read("notifier_config.ini")


def epoch_to_local(timestamp):
    """Converts an epoch timestamp to a human-readable local time string."""
    os.environ['TZ'] = config['DEFAULT']['TIMEZONE']
    time.tzset()
    local_time = time.localtime(int(timestamp))
    return time.strftime(config['DEFAULT']['TIMESTAMP_FORMAT'], local_time)


def process_completion_queue(sqs=None):
    if not sqs:
        return

    queue_url = config['sqs']['queue_url']
    sender = config['app']['sender']
    job_portal_url = config['app']['job_portal_url']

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

    messages = response.get('Messages', [])
    for message in messages:
        try:
            body = json.loads(message['Body'])
            job_data = json.loads(body['Message'])
            job_id = job_data['job_id']
            complete_time = epoch_to_local(job_data['time'])
            user_id = job_data['user_id']
            receipt_handle = message['ReceiptHandle']
        except Exception as e:
            print(f"Error extracting message data: {e}")
            continue

        profile = helpers.get_user_profile(id=user_id)
        recipient_email = profile[2]
        subject = f"Your job {job_id} is complete"
        body_text = (
            f"Your processing job completed at {complete_time}.\n"
            f"View results here: {job_portal_url}/{job_id}"
        )
        try:
            helpers.send_email_ses(recipient_email, sender, subject, body_text)
        except ClientError as e:
            print(f"Error sending email: {str(e)}")
            continue

        try:
            sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=receipt_handle
            )
        except ClientError as e:
            print(f"Error deleting message: {str(e)}")


def main():
    sqs = boto3.client("sqs", region_name=config["aws"]["AwsRegionName"])
    while True:
        process_completion_queue(sqs)


if __name__ == "__main__":
    main()

import os


try:
    with open("/home/ubuntu/.launch_user", "r") as file:
        iam_username = file.read().replace("\n", "")
except FileNotFoundError as e:
    if "LAUNCH_USER" in os.environ:
        iam_username = os.environ["LAUNCH_USER"]
    else:
        print("Unable to find launch user name in local file or environment!")
        raise e


class Config(object):

    CSRF_ENABLED = True

    AWS_REGION_NAME = "us-east-1"

    DYNAMODB_JOBS_TABLE = os.environ.get("JOBS_TABLE", f"{iam_username}_jobs")

    SQS_ARCHIVE_QUEUE_URL = os.environ.get("SQS_ARCHIVE_QUEUE_URL", "YOUR_SQS_ARCHIVE_QUEUE_URL")
    WAIT_TIME = 20
    MAX_MESSAGES = 10

    S3_OUTPUT_BUCKET = os.environ.get("OUTPUT_BUCKET", "YOUR_OUTPUT_BUCKET")

    GLACIER_VAULT = os.environ.get("GLACIER_VAULT", "YOUR_GLACIER_VAULT")

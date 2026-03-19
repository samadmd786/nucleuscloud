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

    AWS_REGION_NAME = (
        os.environ["AWS_REGION_NAME"]
        if ("AWS_REGION_NAME" in os.environ)
        else "us-east-1"
    )

    AWS_S3_INPUTS_BUCKET = os.environ.get("INPUT_BUCKET", "YOUR_INPUT_BUCKET")
    AWS_S3_RESULTS_BUCKET = os.environ.get("OUTPUT_BUCKET", "YOUR_OUTPUT_BUCKET")

    AWS_SNS_RESULTS_TOPIC_ARN = os.environ.get("SNS_RESULTS_TOPIC_ARN", "YOUR_SNS_RESULTS_TOPIC_ARN")

    AWS_DYNAMODB_JOBS_TABLE = os.environ.get("JOBS_TABLE", f"{iam_username}_jobs")

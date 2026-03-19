import boto3
import json
import os

from botocore.exceptions import ClientError

base_dir = os.path.abspath(os.path.dirname(__file__))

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
    APP_LOG_LEVEL = (
        os.environ["APP_LOG_LEVEL"] if ("APP_LOG_LEVEL" in os.environ) else "INFO"
    )
    APP_LOG_FILE_PATH = base_dir + (
        os.environ["APP_LOG_FILE_PATH"]
        if ("APP_LOG_FILE_PATH" in os.environ)
        else "/log"
    )
    APP_LOG_FILE_NAME = (
        os.environ["APP_LOG_FILE_NAME"]
        if ("APP_LOG_FILE_NAME" in os.environ)
        else "app.log"
    )

    WSGI_SERVER = "werkzeug"
    CSRF_ENABLED = True

    SSL_CERT_PATH = (
        os.environ["SSL_CERT_PATH"]
        if ("SSL_CERT_PATH" in os.environ)
        else "ssl/cert.crt"
    )
    SSL_KEY_PATH = (
        os.environ["SSL_KEY_PATH"]
        if ("SSL_KEY_PATH" in os.environ)
        else "ssl/cert.key"
    )

    AWS_PROFILE_NAME = (
        os.environ["AWS_PROFILE_NAME"] if ("AWS_PROFILE_NAME" in os.environ) else None
    )
    AWS_REGION_NAME = (
        os.environ["AWS_REGION_NAME"]
        if ("AWS_REGION_NAME" in os.environ)
        else "us-east-1"
    )

    asm = boto3.client("secretsmanager", region_name=AWS_REGION_NAME)

    try:
        asm_response = asm.get_secret_value(SecretId="app/web_server")
        flask_secret = json.loads(asm_response["SecretString"])
    except ClientError as e:
        print(f"Unable to retrieve Flask secret: {e}")
        raise e
    SECRET_KEY = flask_secret["flask_secret_key"]

    try:
        asm_response = asm.get_secret_value(SecretId="rds/accounts_database")
        rds_secret = json.loads(asm_response["SecretString"])
    except ClientError as e:
        print(f"Unable to retrieve database credentials: {e}")
        raise e

    if "ACCOUNTS_DATABASE_TABLE" in os.environ:
        SQLALCHEMY_DATABASE_TABLE = os.environ["ACCOUNTS_DATABASE_TABLE"]
    else:
        SQLALCHEMY_DATABASE_TABLE = f"{iam_username}_accounts"

    SQLALCHEMY_DATABASE_URI = (
        "postgresql://"
        + rds_secret["username"]
        + ":"
        + rds_secret["password"]
        + "@"
        + rds_secret["host"]
        + ":"
        + str(rds_secret["port"])
        + "/"
        + SQLALCHEMY_DATABASE_TABLE
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = True

    try:
        asm_response = asm.get_secret_value(SecretId="globus/auth_client")
        globus_auth = json.loads(asm_response["SecretString"])
    except ClientError as e:
        print(f"Unable to retrieve Globus Auth credentials: {e}")
        raise e

    APP_CLIENT_ID = globus_auth["app_client_id"]
    APP_CLIENT_SECRET = globus_auth["app_client_secret"]
    GLOBUS_AUTH_LOGOUT_URI = "https://auth.globus.org/v2/web/logout"

    # Stripe
    STRIPE_PUBLIC_KEY = os.environ.get("STRIPE_PUBLIC_KEY", "YOUR_STRIPE_PUBLIC_KEY")
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "YOUR_STRIPE_SECRET_KEY")
    STRIPE_PRICE_ID = os.environ.get("STRIPE_PRICE_ID", "YOUR_STRIPE_PRICE_ID")

    AWS_SIGNED_REQUEST_EXPIRATION = 60
    AWS_S3_INPUTS_BUCKET = os.environ.get("INPUT_BUCKET", "YOUR_INPUT_BUCKET")
    AWS_S3_RESULTS_BUCKET = os.environ.get("OUTPUT_BUCKET", "YOUR_OUTPUT_BUCKET")
    AWS_S3_KEY_PREFIX = f"{iam_username}/"
    AWS_S3_ACL = "private"
    AWS_S3_ENCRYPTION = "AES256"

    AWS_GLACIER_VAULT = os.environ.get("GLACIER_VAULT", "YOUR_GLACIER_VAULT")

    AWS_SNS_JOB_REQUEST_TOPIC = os.environ.get(
        "SNS_JOB_REQUEST_TOPIC", "YOUR_SNS_JOB_REQUEST_TOPIC_ARN"
    )
    AWS_SNS_JOB_THAW = os.environ.get(
        "SNS_JOB_RESTORE_TOPIC", "YOUR_SNS_JOB_RESTORE_TOPIC_ARN"
    )

    AWS_SQS_REQUESTS_QUEUE_NAME = os.environ.get(
        "SQS_JOB_REQUESTS_QUEUE", f"{iam_username}_job_requests"
    )

    DYNAMODB_JOBS_TABLE = os.environ.get("JOBS_TABLE", f"{iam_username}_jobs")

    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_SENDER", "YOUR_SENDER_EMAIL")

    FREE_USER_DATA_RETENTION = 300

    TIMEZONE = "America/Chicago"
    TIMESTAMP_FORMAT = "%Y-%m-%d @ %H:%M:%S"


class DevelopmentConfig(Config):
    DEBUG = True
    APP_LOG_LEVEL = "DEBUG"


class ProductionConfig(Config):
    DEBUG = False
    APP_LOG_LEVEL = "INFO"
    SSL_CERT_PATH = (
        os.environ["SSL_CERT_PATH"]
        if ("SSL_CERT_PATH" in os.environ)
        else "/usr/local/src/ssl/cert.crt"
    )
    SSL_KEY_PATH = (
        os.environ["SSL_KEY_PATH"]
        if ("SSL_KEY_PATH" in os.environ)
        else "/usr/local/src/ssl/cert.key"
    )

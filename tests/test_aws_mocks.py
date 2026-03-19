import os
import pytest
import boto3
from moto import mock_aws

@pytest.fixture
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

@pytest.fixture
def s3_client(aws_credentials):
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        yield client

@pytest.fixture
def sqs_client(aws_credentials):
    with mock_aws():
        client = boto3.client("sqs", region_name="us-east-1")
        yield client

@pytest.fixture
def dynamodb_client(aws_credentials):
    with mock_aws():
        client = boto3.client("dynamodb", region_name="us-east-1")
        yield client

def test_s3_bucket_creation(s3_client):
    """Verifies that the mock S3 client can successfully provision and list object storage buckets."""
    s3_client.create_bucket(Bucket="nucleuscloud-test-bucket")
    
    response = s3_client.list_buckets()
    assert len(response["Buckets"]) == 1
    assert response["Buckets"][0]["Name"] == "nucleuscloud-test-bucket"

def test_sqs_message_publishing(sqs_client):
    """Verifies that the SQS broker correctly enqueues and dequeues asynchronous payloads."""
    queue = sqs_client.create_queue(QueueName="NucleusCloud-TestQueue")
    queue_url = queue["QueueUrl"]
    
    sqs_client.send_message(QueueUrl=queue_url, MessageBody="Test Payload 1")
    
    response = sqs_client.receive_message(QueueUrl=queue_url)
    assert len(response.get("Messages", [])) == 1
    assert response["Messages"][0]["Body"] == "Test Payload 1"

def test_dynamodb_table_operations(dynamodb_client):
    """Verifies that DynamoDB tables can be dynamically built and queried in memory."""
    dynamodb_client.create_table(
        TableName="NucleusCloud_Jobs",
        KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST"
    )
    
    dynamodb_client.put_item(
        TableName="NucleusCloud_Jobs",
        Item={
            "job_id": {"S": "job-abc-123"},
            "status": {"S": "PENDING"}
        }
    )
    
    response = dynamodb_client.get_item(
        TableName="NucleusCloud_Jobs",
        Key={"job_id": {"S": "job-abc-123"}}
    )
    
    assert "Item" in response
    assert response["Item"]["status"]["S"] == "PENDING"

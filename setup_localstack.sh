#!/bin/bash
# setup_localstack.sh
# Provisions local robust infrastructure in LocalStack container replacing the live cloud

export AWS_DEFAULT_REGION=us-east-1
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test

echo "Waiting for LocalStack to initialize..."
sleep 5

echo "Creating S3 Buckets..."
aws --endpoint-url=http://localhost:4566 s3 mb s3://nucleuscloud-inputs
aws --endpoint-url=http://localhost:4566 s3 mb s3://nucleuscloud-results

echo "Creating SNS Topics..."
aws --endpoint-url=http://localhost:4566 sns create-topic --name NucleusCloud-JobRequests
aws --endpoint-url=http://localhost:4566 sns create-topic --name NucleusCloud-JobRestore
aws --endpoint-url=http://localhost:4566 sns create-topic --name NucleusCloud-ArchiveRequests

echo "Creating SQS Queues..."
aws --endpoint-url=http://localhost:4566 sqs create-queue --queue-name NucleusCloud-JobRequestsQueue
aws --endpoint-url=http://localhost:4566 sqs create-queue --queue-name NucleusCloud-JobRestoreQueue

echo "Creating DynamoDB Table..."
aws --endpoint-url=http://localhost:4566 dynamodb create-table \
    --table-name NucleusCloud_Jobs \
    --attribute-definitions AttributeName=job_id,AttributeType=S \
    --key-schema AttributeName=job_id,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST \
    --region us-east-1

echo "LocalStack AWS resources initialized successfully!"

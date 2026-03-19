import sys
import time
import driver
import boto3
import os
from botocore.exceptions import ClientError
import configparser
import json


class Timer(object):
    def __init__(self, verbose=True):
        self.verbose = verbose

    def __enter__(self):
        self.start = time.time()
        return self

    def __exit__(self, *args):
        self.end = time.time()
        self.secs = self.end - self.start
        if self.verbose:
            print(f"Approximate runtime: {self.secs:.2f} seconds")


if __name__ == '__main__':
    config = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
    config.read('pipeline_config.ini')
    INPUT_EXT = config['pipeline'].get('InputFileExt', '.vcf').strip('"')
    OUTPUT_EXT = config['pipeline'].get('OutputFileExt', '.annot.vcf').strip('"')
    LOG_EXT = config['pipeline'].get('LogFileExt', '.count.log').strip('"')
    SNS_RESULT_URL = config['sns']['results_topic_arn']

    if len(sys.argv) > 3:
        input_file_name = sys.argv[1]
        s3_key_base = sys.argv[2]
        job_id = sys.argv[3]
        s3_result_key = s3_key_base.replace(INPUT_EXT, OUTPUT_EXT)
        s3_log_key = s3_key_base + LOG_EXT
        result_file = input_file_name.replace(INPUT_EXT, OUTPUT_EXT)
        log_file = input_file_name + LOG_EXT
        job_status = "COMPLETED"

        if os.path.getsize(input_file_name) == 0:
            print(f"Error: Input file {input_file_name} is empty.")
            job_status = "FAILED"

        if job_status != "FAILED":
            with Timer():
                with open(log_file, 'w') as f:
                    sys.stdout = f
                    try:
                        driver_input_type = INPUT_EXT.lstrip('.')
                        driver.run(input_file_name, driver_input_type)
                    except Exception as e:
                        print(f"Driver execution failed: {e}")
                        job_status = "FAILED"
                    finally:
                        sys.stdout = sys.__stdout__

        config = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
        config.read('pipeline_config.ini')

        bucket = config['s3']['OutputBucketName']
        region = config['aws']['AwsRegionName']
        table_name = config['app']['JobsTable']
        state_machine_arn = config['step']['StateMachineArn']

        s3_client = boto3.client('s3', region_name=region)
        dynamodb = boto3.client('dynamodb', region_name=region)
        sfn = boto3.client('stepfunctions', region_name=region)
        sns = boto3.client('sns', region_name=region)

        if os.path.exists(result_file):
            try:
                s3_client.upload_file(result_file, bucket, s3_result_key)
                print(f"Uploaded result to {bucket}/{s3_result_key}")
            except ClientError as e:
                print(e)
        else:
            print(f"Result file {result_file} not found. Skipping upload.")
            if job_status == "COMPLETED":
                job_status = "FAILED"

        if os.path.exists(log_file):
            try:
                s3_client.upload_file(log_file, bucket, s3_log_key)
                print(f"Uploaded log to {bucket}/{s3_log_key}")
            except ClientError as e:
                print(f"Failed to upload log file: {e}")

        try:
            if os.path.exists(result_file): os.remove(result_file)
            if os.path.exists(log_file): os.remove(log_file)
            if os.path.exists(input_file_name): os.remove(input_file_name)

            job_dir = os.path.dirname(input_file_name)
            if os.path.exists(job_dir):
                os.rmdir(job_dir)
        except OSError as e:
            print(e)

        try:
            current_time = str(int(time.time()))
            dynamodb.update_item(
                TableName=table_name,
                Key={'job_id': {'S': job_id}},
                UpdateExpression="SET job_status = :status, \
                                  s3_results_bucket = :res_bucket, \
                                  s3_key_result_file = :res_key, \
                                  s3_key_log_file = :log_key, \
                                  complete_time = :time",
                ExpressionAttributeValues={
                    ':status': {'S': job_status},
                    ':res_bucket': {'S': bucket},
                    ':res_key': {'S': s3_result_key},
                    ':log_key': {'S': s3_log_key},
                    ':time': {'N': current_time}
                }
            )
            user_id = s3_result_key.split('/')[1]
            data = {
                'job_id': job_id,
                'status': job_status,
                'res_key': s3_result_key,
                'log_key': s3_log_key,
                'time': current_time,
                'user_id': user_id
            }

            if job_status == "COMPLETED":
                try:
                    sns.publish(
                        TopicArn=SNS_RESULT_URL,
                        Message=json.dumps(data),
                    )
                except ClientError as e:
                    print(f"SNS publish failed: {e}")

                try:
                    sfn.start_execution(
                        stateMachineArn=state_machine_arn,
                        name=job_id,
                        input=json.dumps(data)
                    )
                    print("State machine execution started.")
                except ClientError as e:
                    print(f"State machine execution failed: {e}")
                except Exception as e:
                    print(f"State machine execution failed: {e}")

        except ClientError as e:
            print("Client error", str(e))
        except Exception as e:
            print(f"DB Update Error: {e}")

    else:
        print("A valid .vcf file must be provided as input to this program.")
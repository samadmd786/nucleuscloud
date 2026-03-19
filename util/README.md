# Utilities

Backend utility services for NucleusCloud.

## Services

### `/archiver`
Flask webhook app that receives SNS notifications and moves Basic-tier results to Glacier cold storage.
- `archiver.py` - Main Flask app, listens for POST to `/sync`
- `archiver_config.py` - Configuration (reads from env vars)
- `start_archiver.sh` - Starts the uwsgi server

### `/retriever`
SQS polling script that initiates Glacier retrieval when a user upgrades to Pro.
- `retriever.py` - Main polling loop
- `retriever_config.ini` - Configuration
- `start_retriever.sh` - Runs the script

### `/restorer`
AWS Lambda function that copies thawed Glacier data back to S3.
- `restorer.py` - Lambda handler

### `/notifier`
SQS polling script that sends job completion emails via SES.
- `notifier.py` - Main polling loop
- `notifier_config.ini` - Configuration
- `start_notifier.sh` - Runs the script

## Shared Configuration

`util_config.ini` — shared base configuration read by all utility scripts. Set `YOUR_*` values before running.

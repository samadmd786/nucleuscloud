# NucleusCloud

A cloud-native bioinformatics variant processing pipeline built entirely on AWS primitives. 

NucleusCloud accepts genomic VCF files, runs intensive variant analysis pipelines asynchronously, and securely stores the results. It features a fully-fledged Flask web frontend for job management, authentication, payment processing, and scalable file retrieval.



## Key Features

- **Event-Driven Architecture**: Fully decoupled microservices utilizing AWS SQS, SNS, and Step Functions for orchestration.
- **Automated Cold Storage**: Cost-effective lifecycle management that automatically migrates idle Basic-tier data to AWS Glacier.
- **Premium Tier Upgrades**: Stripe integration for recurring subscription management, unlocking unlimited upload sizes and automated Expedited/Standard Glacier data restoration.
- **Secure Authentication**: Integrated with Globus Auth for robust user identity management.
- **Background Processing**: Dedicated asynchronous worker nodes handle intensive genomic processing without blocking the UI.
- **Resilient Infrastructure**: Auto-scaling groups and multi-AZ deployment ready via the provided AWS bootstrapping scripts.

## Architecture

NucleusCloud operates as a distributed, fully event-driven system:

- **Web Frontend** — Flask application handling file uploads (via signed S3 URLs), Globus Auth, and Stripe webhooks.
- **Worker Node** — SQS-driven analyzer instance that pulls VCF files from S3, executes the pipeline, uploads results back to S3, and triggers delay-based Step Functions.
- **Archiver Service** — SNS-triggered webhook Flask app that migrates Basic-tier results to Glacier cold storage after a configurable delay period expires.
- **Retriever Service** — SQS polling script that initiates Glacier retrieval batches (prioritizing Expedited with Standard fallback) when a user upgrades to Pro.
- **Restorer Function** — AWS Lambda function invoked by Glacier SNS notifications to copy fully restored data from cold storage back up to hot S3.
- **Notifier Service** — SQS polling script responsible for sending completion/failure emails via AWS SES.

```text
User → Web App → SNS → SQS → Worker (EC2)
                                   ↓
                              S3 (results)
                                   ↓
                         Step Function (delay)
                                   ↓
                         SNS → Archiver (Glacier)
```

## Directory Structure

```text
.
├── pipeline/          # Asynchronous analysis worker and execution logic
│   ├── worker.py          # SQS message consumer, spawns analysis jobs
│   ├── execute.py         # Runs variant processing, uploads to S3, updates DynamoDB
│   ├── webhook.py         # Alternative webhook-based job trigger
│   ├── driver.py          # Genomic variant processing driver
│   └── pipeline_config.ini
├── util/              # Distributed backend utility microservices
│   ├── archiver/          # Cold storage lifecycle management (Flask + SNS)
│   ├── retriever/         # Glacier data retrieval orchestrator
│   ├── restorer/          # Lambda function for Glacier-to-S3 hydration
│   ├── notifier/          # Email notifications (AWS SES)
│   └── config.ini         # Shared utility configuration
├── web/               # Core Flask web application
│   ├── app.py             # Application factory
│   ├── views.py           # Controller routes and logic
│   ├── config.py          # Web configurations
│   └── templates/         # UI View pages
├── aws/               # EC2 user-data bootstrap scaling scripts
└── start_all_local.sh # Unified local development runner
```

## Configuration & Setup

NucleusCloud enforces best practices by utilizing environment variables for all AWS resource identifiers—there are **no hardcoded values**. 

### 1. Prerequisites
- **AWS Account**: Active access to S3, SQS, SNS, DynamoDB, Glacier, Step Functions, Lambda, and SES.
- **Stripe Account**: Valid API keys for handling the Premium Tier checkout.
- **Globus Auth**: Registered developer application with valid Client ID & Secret.

### 2. Configure Environment
Provide configuration options by creating `.env` files or properly setting ENV variables to mirror the `*_config.ini` patterns. Key variables for the web app (`web/config.py`) include:

| Variable | Description |
| `INPUT_BUCKET` | S3 bucket for initial User uploads |
| `OUTPUT_BUCKET` | S3 bucket for the processed results |
| `JOBS_TABLE` | DynamoDB tracking table name |
| `SNS_JOB_REQUEST_TOPIC` | SNS topic ARN routing new job requests |
| `SNS_JOB_RESTORE_TOPIC` | SNS topic ARN for triggering restore events |
| `GLACIER_VAULT` | Glacier vault targeted by the Archiver |
| `MAIL_SENDER` | SES verified sender email address |
| `STRIPE_PUBLIC_KEY` | Stripe publishable key |
| `STRIPE_SECRET_KEY` | Stripe secret key |

### 3. Running Locally
For testing, debugging, or personal deployment, you can spin up the entire distributed system locally using the unified setup script. This script boots the Flask router and all individual worker components simultaneously:

```bash
chmod +x start_all_local.sh
./start_all_local.sh
```

*(Press `CTRL+C` at any time to softly gracefully terminate all bounded processes).*

### 4. Local Development & Offline Testing

NucleusCloud provides a fully containerized mock AWS environment utilizing LocalStack and Moto for seamless offline iteration.

1. **Start the Mock Cloud**: Run `docker compose up -d` in the root directory. This spins up the LocalStack container mapped to port `4566`.
2. **Provision Resources**: Execute `./setup_localstack.sh` to dynamically instantiate your replica S3 buckets, SQS queues, SNS topics, and DynamoDB tables directly on your laptop.
3. **Execute Unit Tests**: Native `boto3` mocking is configured in the `tests/` directory. Simply run:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r tests/requirements.txt
   python3 -m pytest tests/
   ```

## User Tiers

NucleusCloud implements functional logic to differentiate platform access:
- **Basic Tier** — Imposes a 150KB VCF file size upload limit; processed analysis results are aggressively archived to Glacier cold storage after a temporary 5-minute configurable grace period.
- **Premium (Pro) Tier** — Unlocks completely unlimited file sizes; results are preserved in S3 indefinitely for immediate access. Immediate automated Glacier hydration and restoration procedures run on historical data upon upgrade.

## Tech Stack

- **Backend**: Python 3.9+, Flask, boto3, PostgreSQL (RDS)
- **Frontend**: HTML5, Vanilla CSS, Bootstrap Toolkit, jQuery
- **Cloud (AWS)**: S3, SQS, SNS, DynamoDB, Lambda, Step Functions, Glacier, SES, EC2 Autoscaling
- **Third-Party Integrations**: Stripe API, Globus Auth

---

## Deploy via CloudFormation

A complete Infrastructure-as-Code `template.yaml` is provided to spin up the entire AWS environment dynamically.

> **Note on 1-Click Deployment:** Ensure your AWS Secrets Manager contains the required `app/web_server`, `rds/accounts_database`, and `globus/auth_client` configurations before launching your application cluster from the CloudFormation template.

1. Navigate to the AWS CloudFormation Console.
2. Choose **Create stack** -> **With new resources (standard)**.
3. Upload the `template.yaml` file from this repository.
4. Input your `DomainName`, `HostedZoneId` (Route53), and `SenderEmail` for SES.
5. Click deploy! The stack will automatically provision your S3 buckets, SQS queues, SNS topics, DynamoDB tables, Glacier vaults, Step Functions, Lambda algorithms, SES identities, and Route53 DNS records.
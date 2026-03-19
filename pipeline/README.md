This directory must contain the worker related files:
* `analyze.py` - Worker control script; spawns variant processing runner
* `execute.py` - Runs analysis, uploads to S3, updates DynamoDB
* `pipeline_config.ini` - Common configuration options for analyze.py and execute.py
* `start_worker.sh` - Runs the worker script

For those that convert the worker to run as a Flask app with a webhook, you must include:
* `webhook.py` - Worker Flask app
* `webhook_config.py` - Configuration options for webhook.
* `start_webhook.py` - Runs the worker Flask app

The worker Flask app must listen for requests on port 5000, as defined in `start_webhook.sh`.

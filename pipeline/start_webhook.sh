#!/bin/bash

# start_webhook.sh
# Runs the worker as a webhook Flask app

export APP_HOME=/home/ubuntu/nucleuscloud/pipeline
export SOURCE_HOST=0.0.0.0
export HOST_PORT=5000

cd $APP_HOME

/home/ubuntu/.virtualenvs/nucleuscloud/bin/uwsgi \
    --chdir $APP_HOME \
    --enable-threads \
    --http $SOURCE_HOST:$HOST_PORT \
    --log-master \
    --manage-script-name \
    --mount /webhook=webhook:app \
    --socket /tmp/webhook.sock \
    --processes 1 \
    --vacuum
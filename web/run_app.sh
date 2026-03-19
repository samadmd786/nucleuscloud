#!/bin/bash

# run_app.sh
# Runs the web app using uwsgi

SSL_CERT_PATH=${SSL_CERT_PATH:-/usr/local/src/ssl/cert.crt}
SSL_KEY_PATH=${SSL_KEY_PATH:-/usr/local/src/ssl/cert.key}

APP_BASE=/home/ubuntu/nucleuscloud

cd $APP_BASE

if [ -f "$APP_BASE/.env" ]; then
    source $APP_BASE/.env
else
    export APP_WEB_HOME=$APP_BASE/web
    export APP_LOG_FILE_NAME=app.log
    export APP_SOURCE_HOST=0.0.0.0
    export APP_HOST_PORT=4433
    export ACCOUNTS_DATABASE_TABLE="nucleuscloud_accounts"
fi

[[ -d $APP_WEB_HOME/log ]] || mkdir $APP_WEB_HOME/log
if [ ! -e $APP_WEB_HOME/log/$APP_LOG_FILE_NAME ]; then
    touch $APP_WEB_HOME/log/$APP_LOG_FILE_NAME;
fi

LOG_TARGET=$APP_WEB_HOME/log/$APP_LOG_FILE_NAME

if [ "$1" = "console" ]; then
    /home/ubuntu/.virtualenvs/nucleuscloud/bin/uwsgi \
        --chdir $APP_WEB_HOME \
        --enable-threads \
        --https $APP_SOURCE_HOST:$APP_HOST_PORT,$SSL_CERT_PATH,$SSL_KEY_PATH \
        --log-master \
        --manage-script-name \
        --mount /=app:app \
        --socket /tmp/app.sock \
        --processes 1 \
        --vacuum
else
    /home/ubuntu/.virtualenvs/nucleuscloud/bin/uwsgi \
        --chdir $APP_WEB_HOME \
        --enable-threads \
        --https $APP_SOURCE_HOST:$APP_HOST_PORT,$SSL_CERT_PATH,$SSL_KEY_PATH \
        --log-master \
        --logger file:logfile=$LOG_TARGET,maxsize=500000 \
        --manage-script-name \
        --master \
        --mount /=app:app \
        --socket /tmp/app.sock \
        --processes 1 \
        --vacuum
fi

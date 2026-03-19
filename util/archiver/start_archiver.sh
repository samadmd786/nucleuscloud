#!/bin/bash

# start_archiver.sh
# Runs the archiver utility as a web server

export APP_HOME=/home/ubuntu/nucleuscloud/util/archiver
export SOURCE_HOST=0.0.0.0
export HOST_PORT=5001

cd $APP_HOME

/home/ubuntu/.virtualenvs/nucleuscloud/bin/uwsgi \
    --chdir $APP_HOME \
    --enable-threads \
    --http $SOURCE_HOST:$HOST_PORT \
    --log-master \
    --manage-script-name \
    --mount /archiver=archiver:app \
    --socket /tmp/archiver.sock \
    --processes 1 \
    --vacuum
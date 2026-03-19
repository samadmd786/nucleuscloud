#!/bin/bash

# start_worker.sh
# Runs the worker polling script

cd /home/ubuntu/nucleuscloud/pipeline
source /home/ubuntu/.virtualenvs/nucleuscloud/bin/activate
/home/ubuntu/.virtualenvs/nucleuscloud/bin/python /home/ubuntu/nucleuscloud/pipeline/worker.py
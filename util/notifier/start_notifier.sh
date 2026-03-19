#!/bin/bash

# start_notifier.sh
# Runs the notifier utility

cd /home/ubuntu/nucleuscloud/util/notifier
source /home/ubuntu/.virtualenvs/nucleuscloud/bin/activate
/home/ubuntu/.virtualenvs/nucleuscloud/bin/python /home/ubuntu/nucleuscloud/util/notifier/notifier.py
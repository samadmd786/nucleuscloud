#!/bin/bash

# start_retriever.sh
# Runs the cold storage retrieval utility

cd /home/ubuntu/nucleuscloud/util/retriever
source /home/ubuntu/.virtualenvs/nucleuscloud/bin/activate
/home/ubuntu/.virtualenvs/nucleuscloud/bin/python /home/ubuntu/nucleuscloud/util/retriever/retriever.py
#!/bin/bash
# start_all_local.sh
# Quickly spin up all NucleusCloud microservices natively on your developer machine,
# bypassing the uwsgi and ubuntu user wrappers expected on EC2 hardware.

echo "Starting NucleusCloud services locally..."

BASE_DIR=$(pwd)

if [ -f "$BASE_DIR/venv/bin/activate" ]; then
    source "$BASE_DIR/venv/bin/activate"
else
    echo "Warning: Local Python Virtual Env ('venv') not found."
fi

# 1. Start the Variant Analysis Worker (Webhook payload receiver on 5002)
cd "$BASE_DIR/pipeline" || exit
python3 -m flask --app webhook.py run --port 5002 &
WORKER_PID=$!
echo "[Worker] Started (PID: $WORKER_PID)"

# 2. Start the Archiver webhook
cd "$BASE_DIR/util/archiver" || exit
python3 -m flask --app archiver.py run --port 5001 &
ARCHIVER_PID=$!
echo "[Archiver] Started (PID: $ARCHIVER_PID)"

# 3. Start the Retriever service
cd "$BASE_DIR/util/retriever" || exit
python3 retriever.py &
RETRIEVER_PID=$!
echo "[Retriever] Started (PID: $RETRIEVER_PID)"

# 4. Start the Notifier email service
cd "$BASE_DIR/util/notifier" || exit
python3 notifier.py &
NOTIFIER_PID=$!
echo "[Notifier] Started (PID: $NOTIFIER_PID)"

# 5. Start the Flask Web App (Globus redirect whitelists usually expect 4433)
cd "$BASE_DIR/web" || exit
python3 -m flask --app app.py run --port 4433 &
WEB_PID=$!
echo "[Web App] Started (PID: $WEB_PID)"

# Trap CTRL+C to kill all background services gracefully
function cleanup {
  echo ""
  echo "Shutting down all NucleusCloud services..."
  kill $WORKER_PID $ARCHIVER_PID $RETRIEVER_PID $NOTIFIER_PID $WEB_PID 2>/dev/null
  echo "All services stopped."
  exit
}

trap cleanup INT TERM

echo "All local services are running! Press CTRL+C to stop."

# Keep script alive to catch the trap
wait

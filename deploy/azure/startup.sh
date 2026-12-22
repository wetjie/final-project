#!/bin/sh
# App Service (Linux, Python 3.12) startup command: sh deploy/azure/startup.sh
# Runs from the deployed package root, with Oryx's virtual environment active.
set -e

# MediaPipe's task library loads libEGL / libGLESv2 even on the CPU, and the OpenCV build that MediaPipe pulls in
# needs libGL and GLib (16 Nov 2026: "libGL.so.1: cannot open shared object file"); the App Service image lacks them.
if ! ldconfig -p | grep -q "libEGL.so.1" || ! ldconfig -p | grep -q "libGL.so.1"; then
  apt-get update -qq && apt-get install -y -qq --no-install-recommends libegl1 libgles2 libgl1 libglib2.0-0 >/dev/null
fi

# The MediaPipe pose model (Apache-2.0) is not in the repository: download it once to the persistent /home share and
# require the same file as on the development PC and in CI.
MODEL="${GAIT_POSE_MODEL_PATH:-/home/models/pose_landmarker_heavy.task}"
SHA=64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b
if [ ! -f "$MODEL" ]; then
  mkdir -p "$(dirname "$MODEL")"
  python -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])" \
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task" \
    "$MODEL.part"
  mv "$MODEL.part" "$MODEL"
fi
echo "$SHA  $MODEL" | sha256sum -c -

mkdir -p "${UPLOAD_DIR:-/home/data/uploads}"
cd backend
python -m flask --app wsgi db upgrade
# one worker: the analysis queue and the alert sweep run inside the process
exec gunicorn --bind=0.0.0.0:"${PORT:-8000}" --workers 1 --threads 4 --timeout 600 wsgi:app

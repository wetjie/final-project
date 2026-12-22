"""Azure Functions for GaitSafe AI (docs/azure-functions.md), Python v2 model, Linux Consumption plan.

- analyse_walk: a session id from the Storage queue ANALYSIS_QUEUE_NAME -> app.analysis.process (gait engine, store,
  alerts). host.json runs one message at a time and the app setting WEBSITE_MAX_DYNAMIC_APPLICATION_SCALE_OUT=1 keeps
  one instance, so a walk is never analysed twice at once.
- live_fall_check: one live camera frame from the Storage queue LIVE_QUEUE_NAME -> app.live_fall.handle_message (the
  live fall check, docs/live-fall-protocol.md; moved here from the web app on 6 Dec 2026, owner, so the pose model
  does not share the web app's one vCPU with the uploads). The single instance keeps each camera's window in memory.
- timer_tick: every 5 minutes, app.analysis.periodic (alert sweep, day finalising, device status, failed pushes,
  expired uploads and recordings, walks waiting too long sent to the queue again).

The package (build_package.py) holds backend/, gait_engine/ and the models next to this file. The recordings are on
an Azure Files share mounted at the same path in the web app and here (UPLOAD_DIR), so stored paths match.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import azure.functions as func

ROOT = Path(__file__).resolve().parent
for folder in ("backend", "gait_engine"):
    if str(ROOT / folder) not in sys.path:
        sys.path.insert(0, str(ROOT / folder))

# MediaPipe's native library needs libEGL / libGLESv2, which the Functions image lacks and cannot install (29 Nov
# 2026: "libEGL.so.1: cannot open shared object file"; LD_LIBRARY_PATH as an app setting did not reach the worker).
# The Debian 12 libglvnd libraries ship in lib/ (build_package.py); loading them here by absolute path, dependencies
# first, lets the dynamic linker match MediaPipe's needs by soname.
GL_LIBS = ("libGLdispatch.so.0", "libGLX.so.0", "libGL.so.1", "libEGL.so.1", "libGLESv2.so.2")
if (ROOT / "lib").is_dir():
    import ctypes
    for _name in GL_LIBS:
        ctypes.CDLL(str(ROOT / "lib" / _name), mode=ctypes.RTLD_GLOBAL)

app = func.FunctionApp()
_flask = None


def flask_app():
    """The backend's Flask app, created once per worker (config from the app settings, ANALYSIS_MODE=queue)."""
    global _flask
    if _flask is None:
        from app import create_app      # the backend package is called `app`
        _flask = create_app()
        if _flask.config["ANALYSIS_MODE"] != "queue":
            raise RuntimeError("The Function needs ANALYSIS_MODE=queue (no worker threads, requeue through the queue).")
    return _flask


@app.queue_trigger(arg_name="msg", queue_name="%ANALYSIS_QUEUE_NAME%", connection="AzureWebJobsStorage")
def analyse_walk(msg: func.QueueMessage) -> None:
    from app.analysis import process
    session_id = msg.get_body().decode("utf-8").strip()
    logging.info("analyse_walk %s (dequeue %s)", session_id, msg.dequeue_count)
    process(flask_app(), session_id)


@app.queue_trigger(arg_name="msg", queue_name="%LIVE_QUEUE_NAME%", connection="AzureWebJobsStorage")
def live_fall_check(msg: func.QueueMessage) -> None:
    from app.live_fall import handle_message
    try:
        handle_message(flask_app(), msg.get_body())
    except Exception:                      # one bad frame is dropped, not retried: the next one comes in a second
        logging.exception("live_fall_check failed (dequeue %s)", msg.dequeue_count)


@app.timer_trigger(arg_name="timer", schedule="0 */5 * * * *", run_on_startup=False)
def timer_tick(timer: func.TimerRequest) -> None:
    from app.analysis import periodic
    logging.info("timer_tick %s", periodic(flask_app()))

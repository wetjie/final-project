"""One end-to-end run through the REAL gait engine (MediaPipe model), on a
synthetic dark video: proves the backend and engine are wired together."""
import io
import tempfile
from pathlib import Path

import pytest

from app.analysis import load_engine

load_engine()
from gait_engine.config import EngineConfig  # noqa: E402

HAVE_MODEL = Path(EngineConfig.from_env().pose.model_path).is_file()


def dark_avi() -> bytes:
    import cv2
    import numpy as np
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "dark.avi"
        w = cv2.VideoWriter(str(p), cv2.VideoWriter_fourcc(*"MJPG"), 20, (320, 240))
        for _ in range(80):
            w.write(np.full((240, 320, 3), 8, np.uint8))
        w.release()
        return p.read_bytes()


@pytest.mark.skipif(not HAVE_MODEL, reason="pose model missing: run gait_engine/scripts/download_pose_model.py")
def test_upload_through_real_engine(client, user, elderly, app):
    r = client.post(f"/api/v1/elderly/{elderly['id']}/recordings",
                    data={"video": (io.BytesIO(dark_avi()), "dark.avi"), "origin": "simulated"}, headers=user["h"])
    rec = r.get_json()["data"]
    assert r.status_code == 202 and rec["status"] == "done"
    a = client.get(f"/api/v1/recordings/{rec['id']}", headers=user["h"]).get_json()["data"]["analysis"]
    codes = {i["code"] for i in a["quality"]["issues"]}
    assert a["quality"]["passed"] is False and {"too_dark", "no_person"} <= codes
    assert a["schema_version"] == "3" and a["engine_versions"]["myogait"] == "0.9.1"
    assert a["quality"]["frames_total"] == 80

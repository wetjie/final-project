# Mock device

`mock_device.py` behaves like the ESP32-S3-CAM. It sends heartbeats and a PIR-triggered frame burst to the backend with a real device key, using exactly the camera's protocol: session → PGB1 chunks → finish. This lets the whole system run without hardware.

Every recording from a device registered with `"is_simulated": true` is stored and shown with **origin = simulated**. Simulated devices can only be created in demo mode (`DEMO_MODE=true`). If the device isn't registered as simulated, the script prints a warning.

## Use

1. Register a simulated device (with your access token):

```powershell
curl.exe -s -X POST "http://127.0.0.1:5000/api/v1/elderly/<elderly_id>/devices" -H "Authorization: Bearer <token>" -H "Content-Type: application/json" -d '{"name":"Mock camera","is_simulated":true}'
```

2. Send a walking video as one burst. It's resampled to `--fps` (default 20, like the ESP32 preview) and resized to 640 px wide, like the camera's VGA output:

```powershell
# from the project folder
.venv\Scripts\python.exe tools\mock_device\mock_device.py --key <device_key> --video path\to\walk.mp4
.venv\Scripts\python.exe tools\mock_device\mock_device.py --key <device_key> --heartbeat-only --repeat 5
```

Options: `--server` (default `http://127.0.0.1:5000`), `--fps`, `--chunk` (frames per upload), and `GAITSAFE_DEVICE_KEY` instead of `--key`.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest tools\mock_device
```

The tests start the real backend on a local HTTP port (in-memory database, fake analyser), send a 3 s video through the mock, and check:
- 60 frames at 20 fps with increasing timestamps
- VGA-width JPEGs
- origin `simulated`
- the device `online` with the heartbeat's measured fps

They also check that a wrong key stops with a clear 401.

# Supervisor's questions (raised before 6 Dec 2026) and where each stands

The questions, as the owner reported them on 6 Dec 2026: the upload is too slow; which person is checked when two
people are in view; uploading and recording; the idle state; falls.

Status words used below:
- **done**: built and tested in this repository.
- **deployed**: running on Azure.
- **owed**: still to be done.

## 1. The upload is too slow

**Measured** (release firmware 0.11.0, owner's room, 6 Dec 2026 01:59-02:04, `firmware/README.md` "Release build
0.11.0"):

| Walk length | End of recording to `done` |
|---|---|
| 14.7 s | 25 s |
| 6.9 s | 10 s |

- Two chunks went up at a time (parallel), at a median of 121 KB/s.
- In the test of 5 Dec (same board, same room) it was 206.5 KB/s.

**Likely cause, not proven**:
- The slowdown began when the live fall check was switched on at 02:00.
- That check ran the pose model inside each live-frame request, on the web app's single vCPU (B1).
- On this PC the model takes 48 ms per frame (median of 30, longest 197 ms). B1 is slower.

**Change (done, not deployed)**: the live fall check moves off the web app, to the Azure Function (owner's
decision, 6 Dec 2026).
- With `LIVE_FALL_MODE=queue`, the live-frame request only puts the frame on the Storage queue `live-frames` and
  answers at once. The web app runs no pose model any more.
- The Function `live_fall_check` takes each frame from the queue and runs the same check
  (`backend/app/live_fall.py` `handle_message`). The Function runs as one instance, so each camera's last seconds
  stay in its memory. A frame older than the last one checked for that camera is skipped.
- Fallback (`LIVE_FALL_MODE=web`, the default): the check runs in one background thread of the web app
  (`LIVE_FALL_ASYNC`), and the request still answers at once.
- Tests: `backend/tests/test_live_fall.py`:
  - queue: the request answers with the frame queued, and a fall sent through the queue raises the alert;
  - background thread: the answer comes back in under 0.2 s while the check takes 0.5 s, and frames that arrive
    faster than the check still raise the alert.

**Owed**:
1. Deploy (web app, Function, queue `live-frames`, two settings).
2. Two walks on the board with the change. Compare the KB/s with 206.5 and the end-to-`done` times with the table
   above.
3. The time from a staged fall to the push, now that the check runs in the Function (a cold start may add delay).
4. A third upload link: possible in memory (heap figures in point 3), to try only after point 2 is measured.

Upgrading the plan to B2 would also help, but it costs money. That is the owner's decision.

## 2. Two people in view: which one is checked

See `docs/two-people-protocol.md`.

**Falls**: still only the followed person is checked (unchanged).
- A check of every person in view was built and tried on the stored recordings (rule 1 of the protocol). The first
  version raised a new false alarm (0412b506: a pose seen on the bed). The second version was not finished.
- The owner dropped it for now (6 Dec 2026). The code stays in the engine but is not used.

**Gait**:
- A recording with a second person in more than 10 % of frames gets no gait values (`multiple_people`). This is
  unchanged.
- A rule to follow the walking person is built and tested on simulated poses only. It stays off until real
  recordings check it.
- The system cannot tell who a person is (no face recognition), so "the person who walks" is the only choice it can
  make.

## 3. Uploading and recording

**How it works**:
- The board holds one recording in its memory: a buffer of up to 6 MB in the 8 MB PSRAM.
- It uploads that recording before it can record the next. A walk that starts during an upload is not recorded
  until the upload ends. This is 10-25 s in the measurements above.
- A person still moving in front of the PIR when the upload ends is recorded at once (`COOLDOWN_MS` 0; the PIR
  rise stays valid while it is HIGH).

**What still works during an upload**:
- Live frames keep going to the server about once a second (`LIVE_DURING_UPLOAD`, tested 5-6 Dec), so a fall during
  an upload is still checked live.
- What is lost is the gait recording of that walk.

**Why not record and upload at the same time**: a second buffer does not fit next to the first one and the three TLS
links (upload, second upload, live). The heap with three links open is 119.4 KB internal, 77.8 KB largest block.

**What shortens the gap**:
- a faster upload (point 1);
- the planned 30 s longest recording (owner's decision of 5 Dec; today it is 45 s).

## 4. The idle state (nobody walking)

> **Unclear**: the owner has not confirmed what the supervisor meant by "idle". This answer covers what the board,
> the server and the app do when nobody is walking.

**Board** (firmware 0.11.0):
- It waits for the PIR.
- Every 2 s it compares a small picture with the last one, to learn the room's own noise (median of the last 30 s).
- It sends a heartbeat every 60 s and asks for the family's camera switch.
- The live picture and the live fall frames are off.
- The camera stays on. The CPU runs at 160 MHz and Wi-Fi modem sleep is on, to limit heat.
- The light is off.
- A PIR rise held for 200 ms starts a recording, unless it came within 3 s after the board's own transmission
  (radio interference).

**Server**: marks the camera offline after 3 minutes without contact, sends one "camera off" alert, and one
"camera back on" alert when contact returns.

**App**:
- Shows whether the camera is online and when it was last seen.
- The family can switch detection off and on, and watch a live picture on request.

**Not measured**: the board's power use when idle.

**If the supervisor meant a person who stays still** (sitting, standing, lying):
- The recording stops after 8 s without movement (`NO_MOVEMENT_STOP_MS`) or 3 s without a person (`STILL_STOP_MS`).
- Live fall frames keep going until the upload ends, then stop. A person who stays still on the floor after a fall
  is therefore watched for under a minute.
- This gap is recorded in `docs/live-fall-protocol.md` and is not solved.

## 5. Falls

**Shipped** (docs/stability-protocol.md §6): lying, or sitting on the floor, for 1 s raises `possible_fall`.

**Live** (docs/live-fall-protocol.md):
- Frames sent about once a second while recording and uploading are checked within seconds.

**Owner's staged falls, 6 Dec 2026**:
- **First** (sitting with the legs stretched towards the camera): missed. The rule does not cover it, and the rule
  was not changed after seeing it.
- **Second**: the live alert reached the phone.
- **Two faults with the second fall**:
  - The alert had no video. The live alert was only joined to its recording when the recording itself showed a
    fall. Fixed, not deployed.
  - The alert was not red and had no picture. The phone ran the APK of 30 Nov, older than that app code. With the
    APK installed at 17:56 on 6 Dec the alerts are red and the video plays (checked on the phone).
- **One fall gave two alerts** (02:35 and 02:37, two recordings of the same fall). Fixed, not deployed:
  - alerts of the same camera within 5 minutes (`FALL_MERGE_S` 300 s) are one fall;
  - a later recording joins the earlier alert instead of raising a new one, so the one alert carries the live
    picture and the video;
  - a live alert is not sent when the same fall already has an alert.
  - Tests: `backend/tests/test_live_fall.py` (4 merge tests).

**App changes (done, new APK built, not installed yet)**:
- A fall alert stays on Home until the family marks it checked; the checked mark is kept on the phone.
- The Notifications page shows 15 alerts, then a "More" button.
- Alert and push texts are shorter. They no longer say "experimental" to the family. The stroke warning signs
  (call 999) stay only in the gait alerts.

**Two people**: point 2.

**Owed**:
1. Deploy.
2. Install the new APK.
3. More staged falls, plus a few normal floor activities, recorded as a test with written rules.

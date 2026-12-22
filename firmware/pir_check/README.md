# PIR check

Finds out why the HC-SR501 triggers with nobody in front of it.

1. Close any serial monitor, then flash: `pio run -t upload` and `pio device monitor` in this folder.
2. **Leave the room within 60 s** (warm-up), and stay out about 5 minutes: 2 min with Wi-Fi off, 2 min with Wi-Fi transmitting.
3. Read the `RESULT` line:
   - **More triggers with Wi-Fi on** → radio interference: put the PIR ≥ 10 cm from the board's antenna (on wires), or power it separately.
   - **Triggers with Wi-Fi off too** → turn the **Sx** (sensitivity) knob anticlockwise, set **Tx** (delay) to minimum, look for heat or air sources (fans, AC, sun, PC vents), add 10–100 µF across the PIR's VCC/GND.
4. Finally walk past the PIR: `[live] PIR HIGH` must still appear.

Flash `gaitsafe_cam` again afterwards.

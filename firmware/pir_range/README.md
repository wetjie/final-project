# PIR range test

Shows how far the HC-SR501 detects someone. The camera, recording and Wi-Fi are off.

1. Close any serial monitor, then flash: `pio run -t upload` in this folder.
2. Blue blink for 60 s: warming up, stay out of the PIR's view.
3. 3 green flashes: ready.
4. Red light = PIR HIGH. Walk towards the PIR and note the distance when the red light comes on.

After the light goes off the HC-SR501 ignores motion for a few seconds. Wait a few seconds with the light off, out of its view, before the next walk.

Flash `gaitsafe_cam` again afterwards.

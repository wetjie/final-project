// docs/app-issues.md U13 (found 22 Nov 2026): the connected app showed sample texts as real ones: Home "Camera on, last
// seen 2 min ago" / "Since 10:50", and every camera in Profile "Last contact 2 min ago" with Home's on/off state.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';

void main() {
  final now = DateTime(2026, 11, 22, 23, 30);

  test('contact times are said from the real time', () {
    expect(contactAgo(null, now), 'never');
    expect(contactAgo(now.subtract(const Duration(seconds: 20)), now), 'just now');
    expect(contactAgo(now.subtract(const Duration(minutes: 7)), now), '7 min ago');
    expect(contactAgo(now.subtract(const Duration(hours: 3)), now), '3 h ago');
    expect(contactAgo(DateTime(2026, 11, 14, 0, 53), now), '14 Nov, 00:53');
  });

  test('Home and Profile use each camera\'s own contact in the connected app', () {
    demo.reset();
    demo.live = true;
    addTearDown(() => demo.live = false);
    demo.cameras = [
      Camera('Corridor ESP32', 'Online', lastSeenAt: now.subtract(const Duration(minutes: 1))),
      Camera('Computer camera', 'Offline', lastSeenAt: DateTime(2026, 11, 22, 2, 7)),
    ];
    expect(demo.cameras.first.online, isTrue);
    expect(demo.cameras.last.online, isFalse);
    expect(demo.cameraOnText(now), 'Camera on, last seen 1 min ago');
    demo.cameras = [Camera('Computer camera', 'Offline', lastSeenAt: DateTime(2026, 11, 22, 2, 7))];
    expect(demo.cameraOffText(now), 'Since 02:07. Walks after that are not seen.');
  });

  test('the sample build keeps its sample texts', () {
    demo.reset();
    expect(demo.cameraOnText(now), 'Camera on, last seen 2 min ago');
    expect(demo.cameraOffText(now), 'Since 10:50. Walks after that are not seen.');
  });
}

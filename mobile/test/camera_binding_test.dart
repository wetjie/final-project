// Binding a camera over Bluetooth (docs/camera-control.md, B2-B3), with a fake camera instead of Bluetooth.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/camera_binding.dart';
import 'package:gaitsafe/ui/tokens.dart';

class FakeLink implements CameraLink {
  FakeLink(this.answers, {this.failWrite = false});
  final bool failWrite;
  final List<BindResult> answers;
  final sent = <Map<String, String>>[];
  bool closed = false;

  @override
  Future<List<WifiNetwork>> networks() async =>
      const [WifiNetwork('Home', -50), WifiNetwork('Cafe', -80, open: true)];

  @override
  Future<BindResult> bind({required String ssid, required String password, required String api, required String key,
      Duration wait = const Duration(seconds: 45)}) async {
    if (failWrite) throw BindFailure('The settings did not reach the camera over Bluetooth (GATT 133).');
    sent.add({'ssid': ssid, 'password': password, 'api': api, 'key': key});
    return answers.removeAt(0);
  }

  @override
  Future<void> close() async => closed = true;
}

class FakeFinder implements CameraFinder {
  FakeFinder(this.link, {this.problem});
  final FakeLink link;
  final String? problem;

  @override
  Future<String?> ready() async => problem;

  @override
  Stream<FoundCamera> scan() => Stream.value(const FoundCamera('AA:BB', 'GaitSafe-1A2B'));

  @override
  Future<CameraLink> connect(FoundCamera c) async => link;
}

Future<void> open(WidgetTester t, CameraFinder f, {VoidCallback? onBound}) async {
  t.view.physicalSize = const Size(390, 1400);
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(MaterialApp(
    home: Scaffold(
      body: BindCameraScreen(cameraName: 'Hall', deviceKey: 'k-123', api: 'http://10.0.0.2:5000', finder: f,
          onBound: onBound),
    ),
  ));
}

void main() {
  setUp(() => webFonts = false);

  test('camera answers and addresses', () {
    expect(resultOf('bound'), BindResult.bound);
    expect(resultOf('wifi_failed:password'), BindResult.wrongPassword);
    expect(resultOf('wifi_failed:not_found'), BindResult.networkNotFound);
    expect(resultOf('server_failed:key'), BindResult.wrongKey);
    expect(resultOf('server_failed:-1'), BindResult.serverUnreachable);
    expect(resultOf('bad_config'), BindResult.badSettings);
    expect(resultOf('wifi_failed:other:2'), BindResult.wifiOther);
    expect(resultOf('wifi_failed:full'), BindResult.wifiFull);
    expect(cameraApiOf('http://10.113.182.140:5000/api/v1'), 'http://10.113.182.140:5000');
    expect(cameraApiOf('https://x.azurewebsites.net/api/v1/'), 'https://x.azurewebsites.net');
    final nets = networksOf('{"networks":[{"ssid":"Ho\\"me","rssi":-40,"open":false},{"ssid":"Free","rssi":-90,"open":true}]}');
    expect(nets.map((n) => n.ssid), ['Ho"me', 'Free']);
    expect(nets.last.open, isTrue);
    expect(networksOf('{"networks":[{"ssid":"Campus","rssi":-50,"open":false,"enterprise":true}]}').single.enterprise,
        isTrue);
  });

  testWidgets('finds the camera, sends the chosen Wi-Fi, and tells a wrong password apart', (t) async {
    final link = FakeLink([BindResult.wrongPassword, BindResult.bound]);
    var bound = 0;
    await open(t, FakeFinder(link), onBound: () => bound++);
    await t.tap(find.text('Search for the camera'));
    await t.pumpAndSettle();
    await t.tap(find.text('GaitSafe-1A2B'));
    await t.pumpAndSettle();
    expect(find.text('Home'), findsOneWidget);
    await t.enterText(find.byType(EditableText), 'wrong');
    await t.tap(find.text('Bind camera'));
    await t.pumpAndSettle();
    expect(find.textContaining('password was not accepted'), findsOneWidget);
    expect(bound, 0);
    await t.enterText(find.byType(EditableText), 'right');
    await t.tap(find.text('Bind camera'));
    await t.pumpAndSettle();
    expect(find.textContaining('Bound.'), findsOneWidget);
    expect(bound, 1);
    expect(link.sent.last, {'ssid': 'Home', 'password': 'right', 'api': 'http://10.0.0.2:5000', 'key': 'k-123'});
  });

  testWidgets('an open network needs no password field', (t) async {
    final link = FakeLink([BindResult.bound]);
    await open(t, FakeFinder(link));
    await t.tap(find.text('Search for the camera'));
    await t.pumpAndSettle();
    await t.tap(find.text('GaitSafe-1A2B'));
    await t.pumpAndSettle();
    await t.tap(find.text('Cafe'));
    await t.pump();
    expect(find.byType(EditableText), findsNothing);
    await t.tap(find.text('Bind camera'));
    await t.pumpAndSettle();
    expect(link.sent.single['ssid'], 'Cafe');
  });

  testWidgets('a refused permission is shown and nothing is searched', (t) async {
    await open(t, FakeFinder(FakeLink([]), problem: 'Turn on Bluetooth to find the camera.'));
    await t.tap(find.text('Search for the camera'));
    await t.pumpAndSettle();
    expect(find.text('Turn on Bluetooth to find the camera.'), findsOneWidget);
    expect(find.text('GaitSafe-1A2B'), findsNothing);
  });

  testWidgets('a failed Bluetooth write is shown as it is, and the page stays usable', (t) async {
    await open(t, FakeFinder(FakeLink([], failWrite: true)));
    await t.tap(find.text('Search for the camera'));
    await t.pumpAndSettle();
    await t.tap(find.text('GaitSafe-1A2B'));
    await t.pumpAndSettle();
    await t.enterText(find.byType(EditableText), 'pw');
    await t.tap(find.text('Bind camera'));
    await t.pumpAndSettle();
    expect(find.textContaining('did not reach the camera over Bluetooth'), findsOneWidget);
    expect(find.text('Bind camera'), findsOneWidget);
  });
}

/// Binding a camera from the app over Bluetooth (docs/camera-control.md, B1–B6).
///
/// The family member holds the camera's button for 5 s; the app finds it, lists the Wi-Fi networks the camera can
/// see, and sends the chosen network, its password (typed here, never stored), the backend address and the camera's
/// device key. The camera tries them and answers: bound, or what went wrong.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_reactive_ble/flutter_reactive_ble.dart';
import 'package:permission_handler/permission_handler.dart';

import 'tokens.dart';
import 'widgets.dart';

// the same UUIDs as firmware/papa_go_cam/include/binding.h
final bindService = Uuid.parse('b5aaf270-5ea8-45b8-b5f0-521ac6f05ed6');
final bindNetworks = Uuid.parse('92e865a1-8278-47bb-9663-835c57f1ba51');
final bindConfig = Uuid.parse('9d19ce5c-e668-4f40-8e4d-b113faab4378');
final bindStatus = Uuid.parse('a9ff66fd-00f3-4745-a3d4-aad6f9d81c77');

/// Binding steps in the phone's log (`adb logcat -s flutter`), without the password or the key.
void bindLog(String message) => debugPrint('[bind] $message');

/// A failure the page shows as it is (e.g. a Bluetooth error).
class BindFailure implements Exception {
  BindFailure(this.message);
  final String message;
  @override
  String toString() => message;
}

class FoundCamera {
  const FoundCamera(this.id, this.name);
  final String id;
  final String name;
}

class WifiNetwork {
  const WifiNetwork(this.ssid, this.rssi, {this.open = false, this.enterprise = false});
  final String ssid;
  final int rssi;
  final bool open;
  final bool enterprise; // needs a user name and sign-in (school / office Wi-Fi): the camera cannot join it
}

/// What the camera says after it tried the settings.
enum BindResult { bound, wrongPassword, networkNotFound, wifiFull, wifiOther, wrongKey, serverUnreachable, badSettings, noAnswer }

/// One connected camera in binding mode.
abstract class CameraLink {
  Future<List<WifiNetwork>> networks();

  /// Sends the settings and waits up to [wait] for the camera's answer.
  Future<BindResult> bind({required String ssid, required String password, required String api, required String key,
      Duration wait = const Duration(seconds: 45)});
  Future<void> close();
}

/// Finding cameras in binding mode; the real one uses Bluetooth, tests use a fake.
abstract class CameraFinder {
  /// Null when ready, else the problem to show (permission refused, Bluetooth off).
  Future<String?> ready();
  Stream<FoundCamera> scan();
  Future<CameraLink> connect(FoundCamera c);
}

BindResult resultOf(String status) => switch (status) {
  'bound' => BindResult.bound,
  'wifi_failed:password' => BindResult.wrongPassword,
  'wifi_failed:not_found' => BindResult.networkNotFound,
  'wifi_failed:full' => BindResult.wifiFull,
  'server_failed:key' => BindResult.wrongKey,
  'bad_config' => BindResult.badSettings,
  _ when status.startsWith('wifi_failed') => BindResult.wifiOther,
  _ when status.startsWith('server_failed') => BindResult.serverUnreachable,
  _ => BindResult.noAnswer,
};

List<WifiNetwork> networksOf(String json) {
  final list = (jsonDecode(json) as Map<String, dynamic>)['networks'] as List<dynamic>? ?? const [];
  return [
    for (final n in list.cast<Map<String, dynamic>>())
      WifiNetwork(n['ssid'] as String, (n['rssi'] as num?)?.toInt() ?? -100,
          open: n['open'] == true, enterprise: n['enterprise'] == true),
  ];
}

/// The camera's backend address: the app's own, without "/api/v1" (the camera adds it).
String cameraApiOf(String appBaseUrl) {
  var s = appBaseUrl.trim();
  while (s.endsWith('/')) {
    s = s.substring(0, s.length - 1);
  }
  return s.endsWith('/api/v1') ? s.substring(0, s.length - '/api/v1'.length) : s;
}

// ------------------------------------------------------------------ Bluetooth

class BleCameraFinder implements CameraFinder {
  BleCameraFinder([FlutterReactiveBle? ble]) : _ble = ble ?? FlutterReactiveBle();
  final FlutterReactiveBle _ble;

  @override
  Future<String?> ready() async {
    final asked = await [Permission.bluetoothScan, Permission.bluetoothConnect].request();
    if (asked.values.any((s) => !s.isGranted)) {
      return 'Allow "Nearby devices" for GaitSafe AI to find the camera.';
    }
    await Permission.locationWhenInUse.request(); // only Android 11 and older need it for a scan
    final status = await _ble.statusStream.firstWhere((s) => s != BleStatus.unknown);
    return switch (status) {
      BleStatus.ready => null,
      BleStatus.poweredOff => 'Turn on Bluetooth to find the camera.',
      BleStatus.locationServicesDisabled => 'Turn on Location to find the camera (older Android).',
      BleStatus.unauthorized => 'Allow "Nearby devices" for GaitSafe AI to find the camera.',
      _ => 'This phone cannot use Bluetooth here.',
    };
  }

  @override
  Stream<FoundCamera> scan() => _ble
      .scanForDevices(withServices: [bindService], scanMode: ScanMode.lowLatency, requireLocationServicesEnabled: false)
      .map((d) => FoundCamera(d.id, d.name.isEmpty ? 'Camera' : d.name));

  @override
  Future<CameraLink> connect(FoundCamera c) async {
    final updates = _ble.connectToDevice(id: c.id, connectionTimeout: const Duration(seconds: 15));
    final connected = Completer<void>();
    final sub = updates.listen(
      (u) {
        if (u.connectionState == DeviceConnectionState.connected && !connected.isCompleted) connected.complete();
      },
      onError: (Object e) {
        if (!connected.isCompleted) connected.completeError(e);
      },
    );
    try {
      await connected.future.timeout(const Duration(seconds: 20));
      bindLog('connected to ${c.name}');
      final mtu = await _ble.requestMtu(deviceId: c.id, mtu: 512);
      bindLog('MTU $mtu');
      await _ble.discoverAllServices(c.id);
      bindLog('services discovered');
    } catch (e) {
      bindLog('connect failed: $e');
      await sub.cancel();
      rethrow;
    }
    return _BleLink(_ble, c.id, sub);
  }
}

class _BleLink implements CameraLink {
  _BleLink(this._ble, this._id, this._connection);
  final FlutterReactiveBle _ble;
  final String _id;
  final StreamSubscription<ConnectionStateUpdate> _connection;

  QualifiedCharacteristic _c(Uuid id) => QualifiedCharacteristic(serviceId: bindService, characteristicId: id, deviceId: _id);

  @override
  Future<List<WifiNetwork>> networks() async {
    final json = utf8.decode(await _ble.readCharacteristic(_c(bindNetworks)));
    bindLog('networks ${json.length} bytes');
    return networksOf(json);
  }

  @override
  Future<BindResult> bind({required String ssid, required String password, required String api, required String key,
      Duration wait = const Duration(seconds: 45)}) async {
    final answers = _ble.subscribeToCharacteristic(_c(bindStatus)).map(utf8.decode).map((s) {
      bindLog('camera says $s');
      return s;
    });
    final done = answers.firstWhere((s) => s != 'waiting' && s != 'trying').timeout(wait);
    final value = utf8.encode(jsonEncode({'ssid': ssid, 'password': password, 'api': api, 'key': key}));
    try {
      await _ble.writeCharacteristicWithResponse(_c(bindConfig), value: value);
      bindLog('settings written (${value.length} bytes, server $api)');
    } catch (e) {
      bindLog('write failed: $e');
      done.ignore();
      throw BindFailure('The settings did not reach the camera over Bluetooth ($e).');
    }
    try {
      return resultOf(await done);
    } on TimeoutException {
      bindLog('no answer within ${wait.inSeconds} s');
      return BindResult.noAnswer;
    } catch (e) {
      // the camera restarts right after "bound", which can drop the link before the answer arrives
      bindLog('answer lost: $e');
      return BindResult.noAnswer;
    }
  }

  @override
  Future<void> close() => _connection.cancel();
}

// ------------------------------------------------------------------ screen

class BindCameraScreen extends StatefulWidget {
  const BindCameraScreen({
    super.key,
    required this.cameraName,
    required this.deviceKey,
    required this.api,
    required this.finder,
    this.onBound,
  });
  final String cameraName;
  final String deviceKey; // shown once by the server; kept only while this page is open
  final String api; // the camera's backend address (cameraApiOf)
  final CameraFinder finder;
  final VoidCallback? onBound;

  @override
  State<BindCameraScreen> createState() => _BindCameraScreenState();
}

enum _Step { start, searching, connecting, wifi, sending, done }

class _BindCameraScreenState extends State<BindCameraScreen> {
  _Step _step = _Step.start;
  String? _problem;
  final _found = <FoundCamera>[];
  StreamSubscription<FoundCamera>? _scan;
  CameraLink? _link;
  List<WifiNetwork> _networks = const [];
  String? _ssid;
  String _password = '';

  @override
  void dispose() {
    _scan?.cancel();
    _link?.close();
    super.dispose();
  }

  void _set(VoidCallback f) {
    if (mounted) setState(f);
  }

  Future<void> _search() async {
    _set(() {
      _problem = null;
      _found.clear();
    });
    final problem = await widget.finder.ready();
    if (problem != null) return _set(() => _problem = problem);
    _set(() => _step = _Step.searching);
    await _scan?.cancel();
    _scan = widget.finder.scan().listen(
      (c) {
        if (_found.every((x) => x.id != c.id)) _set(() => _found.add(c));
      },
      onError: (Object _) => _set(() => _problem = 'Bluetooth search stopped. Try again.'),
    );
  }

  Future<void> _pick(FoundCamera c) async {
    _scan?.cancel(); // not awaited: a finished scan's cancel can resolve late, and nothing depends on it
    _scan = null;
    _set(() => _step = _Step.connecting);
    try {
      final link = await widget.finder.connect(c);
      _link = link;
      final nets = await link.networks();
      _set(() {
        _networks = nets;
        _ssid = nets.where((n) => !n.enterprise).firstOrNull?.ssid;
        _step = _Step.wifi;
      });
    } catch (e) {
      _set(() {
        _step = _Step.start;
        _problem = 'Could not connect to the camera ($e). Hold its button for 5 s again, then search.';
      });
    }
  }

  Future<void> _send() async {
    final ssid = _ssid;
    if (ssid == null || _link == null) return;
    _set(() {
      _problem = null;
      _step = _Step.sending;
    });
    BindResult r;
    try {
      r = await _link!.bind(ssid: ssid, password: _password, api: widget.api, key: widget.deviceKey);
    } catch (e) {
      return _set(() {
        _step = _Step.wifi;
        _problem = e is BindFailure ? e.message : 'Bluetooth error: $e';
      });
    }
    bindLog('result $r');
    if (r == BindResult.bound) {
      _password = '';
      widget.onBound?.call();
      return _set(() => _step = _Step.done);
    }
    _set(() {
      _step = _Step.wifi;
      _problem = switch (r) {
        BindResult.wrongPassword => 'The camera could not join "$ssid": the password was not accepted.',
        BindResult.wifiFull =>
          '"$ssid" is full: too many devices are connected. Raise its device limit or disconnect one, then try again.',
        BindResult.wifiOther =>
          'The camera could not join "$ssid". It works only with 2.4 GHz home Wi-Fi with a password; try again closer to the router.',
        BindResult.networkNotFound => 'The camera cannot see "$ssid" any more. Move it closer to the router.',
        BindResult.wrongKey => 'GaitSafe AI did not accept the camera. Add the camera again.',
        BindResult.serverUnreachable =>
          widget.api.startsWith('https://')
              ? 'The camera joined "$ssid" but cannot reach GaitSafe AI. Check that this Wi-Fi has internet, then try again.'
              // a local test setup (http://<computer>): the developer's hint stays
              : 'The camera joined "$ssid" but cannot reach ${widget.api}. That computer must be on the same Wi-Fi.',
        BindResult.badSettings => 'The camera did not understand the settings. Try again.',
        _ => 'No answer from the camera. If its light turned green it is bound; otherwise try again.',
      };
    });
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Bind ${widget.cameraName}',
      children: [
        ...switch (_step) {
          _Step.start || _Step.searching => _searchPage(),
          _Step.connecting => [_note('Connecting to the camera…')],
          _Step.wifi => _wifiPage(),
          _Step.sending => [_note('The camera is connecting to the Wi-Fi (up to 30 s)…')],
          _Step.done => [
            _note('Bound. The camera restarts and shows as online in about 30 s.'),
            SoftButton('Done', onTap: () => Navigator.pop(context)),
          ],
        },
        if (_problem != null) Text(_problem!, style: body(13, color: C.redAction)),
      ],
    );
  }

  Widget _note(String text) => CardBox(child: Text(text, style: body(14, color: C.inkSoft)));

  List<Widget> _searchPage() => [
    _note('Hold the button on the camera for 5 seconds, until its light blinks blue. Keep this phone near it.'),
    if (_step == _Step.searching)
      RowsCard(
        rows: [
          if (_found.isEmpty)
            const RowTile(
              leading: IconBox(Icons.bluetooth_searching_rounded, bg: C.skyTint, color: C.link),
              title: 'Searching…',
              chevron: false,
            ),
          for (final c in _found)
            RowTile(
              leading: const IconBox(Icons.videocam_outlined, bg: C.tealTint, color: C.teal),
              title: c.name,
              subtitle: 'Tap to bind',
              onTap: () => _pick(c),
            ),
        ],
      ),
    if (_step == _Step.start) SoftButton('Search for the camera', onTap: _search),
  ];

  List<Widget> _wifiPage() => [
    _note('Choose the home Wi-Fi for the camera. The password goes only to the camera; it is not saved.'),
    RowsCard(
      rows: [
        if (_networks.isEmpty)
          const RowTile(
            leading: IconBox(Icons.wifi_off_rounded, bg: C.redTint, color: C.redAction),
            title: 'The camera sees no Wi-Fi',
            chevron: false,
          ),
        for (final n in _networks)
          RowTile(
            leading: IconBox(n.open ? Icons.wifi_rounded : Icons.wifi_password_rounded, bg: C.skyTint, color: C.link),
            title: n.ssid,
            subtitle: n.enterprise
                ? 'Needs a sign-in: not supported'
                : (n.rssi >= -60 ? 'Strong' : (n.rssi >= -75 ? 'Fair' : 'Weak')),
            trailing: n.ssid == _ssid ? const Icon(Icons.check_rounded, color: C.violetLink) : null,
            chevron: false,
            onTap: n.enterprise ? null : () => _set(() => _ssid = n.ssid),
          ),
      ],
    ),
    if (_networks.any((n) => n.ssid == _ssid && !n.open))
      Field(label: 'Wi-Fi password', icon: Icons.lock_outline_rounded, hint: 'Password of $_ssid', password: true,
          onChanged: (v) => _password = v),
    if (_ssid != null) SoftButton('Bind camera', onTap: _send),
  ];
}

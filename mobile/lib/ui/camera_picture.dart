/// The camera's live picture, for aiming it (docs/camera-control.md, C3–C5).
///
/// While the page is open the app says "still watching" every 5 s and fetches the latest frame again as soon as the
/// last one arrived (a short gap between requests), so the picture is as live as camera and network allow.
/// It stops when the page is left, closed with its button, or the app goes to the background; if the app stops
/// asking (lost network, crash) the server ends the picture by itself after 15 s.
library;

import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'tokens.dart';
import 'widgets.dart';

/// The three calls the picture needs; the connected app gives the real ones, tests give fakes.
class LivePicture {
  const LivePicture({required this.start, required this.stop, required this.frame});
  final Future<void> Function() start;
  final Future<void> Function() stop;
  final Future<Uint8List?> Function() frame;
}

class LivePictureScreen extends StatefulWidget {
  const LivePictureScreen({super.key, required this.title, required this.picture, this.cameraOnline = true});
  final String title;
  final LivePicture picture;

  /// An offline camera is not asked at all: the page says so instead of waiting (docs/app-issues.md U43).
  final bool cameraOnline;

  static const renewEvery = Duration(seconds: 5);
  static const fetchEvery = Duration(milliseconds: 80); // the next request starts once the last one is done

  /// With no picture by then the page stops the spinner and says what to check (U27). The camera looks for the
  /// request every 5 s, so a working camera has had several chances by then.
  static const noPictureAfter = Duration(seconds: 20);

  @override
  State<LivePictureScreen> createState() => _LivePictureScreenState();
}

class _LivePictureScreenState extends State<LivePictureScreen> with WidgetsBindingObserver {
  Timer? _renew;
  Timer? _fetch;
  Uint8List? _jpeg;
  bool _on = false;
  bool _busy = false;
  String? _problem;
  double? _fps; // new frames per second actually shown, measured over 2 s
  int _newFrames = 0;
  Timer? _rate;
  Timer? _lateTimer;
  bool _late = false; // no picture after noPictureAfter

  static const _noServer = 'Cannot connect to GaitSafe AI.';
  static const _waiting = 'Waiting for the camera…';
  static const _check = 'Check that it is plugged in and its Wi-Fi is on.';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _start();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _stop();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      if (!_on && mounted) _start();
    } else if (state != AppLifecycleState.inactive) {
      _stop(); // hidden, paused (screen locked, another app) or detached
    }
  }

  Future<void> _start() async {
    if (!widget.cameraOnline) return;
    _on = true;
    _problem = null;
    _late = false;
    _lateTimer?.cancel();
    _lateTimer = Timer(LivePictureScreen.noPictureAfter, () {
      if (mounted && _jpeg == null) setState(() => _late = true);
    });
    await _call(widget.picture.start);
    if (!_on) return;
    _renew = Timer.periodic(LivePictureScreen.renewEvery, (_) => _call(widget.picture.start));
    _fetch = Timer.periodic(LivePictureScreen.fetchEvery, (_) => _get());
    _rate = Timer.periodic(const Duration(seconds: 2), (_) {
      if (!mounted) return;
      setState(() => _fps = _newFrames / 2);
      _newFrames = 0;
    });
    _get();
  }

  void _stop() {
    if (!_on) return;
    _on = false;
    _renew?.cancel();
    _fetch?.cancel();
    _rate?.cancel();
    _lateTimer?.cancel();
    widget.picture.stop().catchError((_) {}); // the server also stops it 15 s after the last call
  }

  Future<void> _call(Future<void> Function() f) async {
    try {
      await f();
    } catch (_) {
      if (mounted) setState(() => _problem = _noServer);
    }
  }

  static bool _same(Uint8List a, Uint8List? b) {
    if (b == null || a.length != b.length) return false;
    for (var i = 0; i < a.length; i += 97) {
      if (a[i] != b[i]) return false;
    }
    return true;
  }

  Future<void> _get() async {
    if (_busy || !_on) return;
    _busy = true;
    try {
      final j = await widget.picture.frame();
      if (!mounted || !_on) return;
      final fresh = j != null && !_same(j, _jpeg);
      if (fresh) _newFrames++;
      setState(() {
        if (j != null) _jpeg = j;
        _problem = j == null ? _waiting : null;
      });
    } catch (_) {
      if (mounted) setState(() => _problem = _noServer);
    } finally {
      _busy = false;
    }
  }

  /// What the black box says before the first picture.
  Widget _noPicture() {
    Widget say(String title, [String? more]) => Padding(
          padding: const EdgeInsets.all(20),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text(title, textAlign: TextAlign.center, style: body(15, weight: FontWeight.w700, color: Colors.white)),
            if (more != null) ...[
              const SizedBox(height: 6),
              Text(more, textAlign: TextAlign.center, style: body(13, color: Colors.white70)),
            ],
          ]),
        );
    if (!widget.cameraOnline) {
      return say('The camera is offline', '$_check When the camera shows Online again, open the picture again.');
    }
    if (_problem == _noServer) return say(_noServer, "Check the phone's internet connection.");
    if (_late) return say('The camera has not sent a picture', _check);
    return Column(mainAxisSize: MainAxisSize.min, children: [
      const SizedBox(
        width: 22,
        height: 22,
        child: CircularProgressIndicator(strokeWidth: 2.4, color: Colors.white),
      ),
      const SizedBox(height: 12),
      Text('Turning on the picture…', style: body(14, color: Colors.white)),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: widget.title,
      children: [
        CardBox(
          padding: const EdgeInsets.all(8),
          child: AspectRatio(
            aspectRatio: 4 / 3,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(14),
              child: Container(
                color: C.ink,
                alignment: Alignment.center,
                child: _jpeg == null
                    ? _noPicture()
                    : Stack(
                        fit: StackFit.expand,
                        children: [
                          Image.memory(_jpeg!, gaplessPlayback: true, fit: BoxFit.contain, semanticLabel: 'Camera picture'),
                          if (_fps != null)
                            Positioned(
                              right: 8,
                              top: 8,
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(8)),
                                child: Text('LIVE · ${_fps!.toStringAsFixed(1)} fps',
                                    style: body(11, weight: FontWeight.w700, color: Colors.white)),
                              ),
                            ),
                        ],
                      ),
              ),
            ),
          ),
        ),
        Text(
          _jpeg != null && _problem != null
              ? _problem!
              : 'Live picture for aiming the camera; walks are not recorded while it is open. Nothing is saved, and '
                  'it stops when you leave.',
          style: body(12, color: C.violetSoft),
        ),
        SoftButton('Close', onTap: () => Navigator.pop(context)),
      ],
    );
  }
}

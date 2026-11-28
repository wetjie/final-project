/// Watching the walk behind an alert, to see whether he is all right (owner, 23 Nov 2026). The camera's frames come
/// with their real capture times (PGB1, `GET /recordings/<id>/burst`) and are shown at those times. Only kept walks
/// can be watched (the server's retention setting); nothing is saved on the phone.
library;

import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'tokens.dart';
import 'widgets.dart';

/// One frame: milliseconds since the walk began, and the JPEG.
typedef WalkFrame = (int, Uint8List);

/// PGB1: the bytes "PGB1", then per frame uint32-LE milliseconds, uint32-LE length and the JPEG.
List<WalkFrame> parsePgb1(Uint8List bytes) {
  if (bytes.length < 4 || String.fromCharCodes(bytes.sublist(0, 4)) != 'PGB1') {
    throw const FormatException('not a PGB1 recording');
  }
  final data = ByteData.sublistView(bytes);
  final frames = <WalkFrame>[];
  var pos = 4;
  while (pos + 8 <= bytes.length) {
    final ts = data.getUint32(pos, Endian.little);
    final len = data.getUint32(pos + 4, Endian.little);
    pos += 8;
    if (pos + len > bytes.length) throw const FormatException('cut-off recording');
    frames.add((ts, Uint8List.sublistView(bytes, pos, pos + len)));
    pos += len;
  }
  return frames;
}

class WalkPlayerScreen extends StatefulWidget {
  const WalkPlayerScreen({super.key, required this.title, required this.load});
  final String title;

  /// The walk's frames, or null when its recording is no longer kept.
  final Future<List<WalkFrame>?> Function() load;

  @override
  State<WalkPlayerScreen> createState() => _WalkPlayerScreenState();
}

class _WalkPlayerScreenState extends State<WalkPlayerScreen> {
  List<WalkFrame>? _frames;
  String? _problem;
  int _i = 0;
  bool _playing = false;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    widget.load().then((f) {
      if (!mounted) return;
      setState(() {
        _frames = f;
        _problem = f == null || f.isEmpty ? 'The recording of this walk is not kept.' : null;
      });
      if (f != null && f.isNotEmpty) _play();
    }).catchError((Object e) {
      if (mounted) setState(() => _problem = 'Could not load the recording. Check the connection and try again.');
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _play() {
    final f = _frames!;
    if (_i >= f.length - 1) _i = 0;
    setState(() => _playing = true);
    _next();
  }

  void _next() {
    final f = _frames!;
    if (!_playing || _i >= f.length - 1) {
      if (mounted) setState(() => _playing = false);
      return;
    }
    final wait = (f[_i + 1].$1 - f[_i].$1).clamp(10, 1000);
    _timer = Timer(Duration(milliseconds: wait), () {
      if (!mounted) return;
      setState(() => _i++);
      _next();
    });
  }

  void _pause() {
    _timer?.cancel();
    setState(() => _playing = false);
  }

  String _sec(int ms) => '${(ms / 1000).toStringAsFixed(1)} s';

  @override
  Widget build(BuildContext context) {
    final f = _frames;
    final ready = f != null && f.isNotEmpty;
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
                child: ready
                    ? Image.memory(f[_i].$2, gaplessPlayback: true, fit: BoxFit.contain, semanticLabel: 'Walk recording')
                    : Text(_problem ?? 'Loading the recording…', style: body(14, color: Colors.white)),
              ),
            ),
          ),
        ),
        if (ready) ...[
          Text('${_sec(f[_i].$1 - f.first.$1)} of ${_sec(f.last.$1 - f.first.$1)}, as filmed by the camera',
              style: body(12, color: C.violetSoft)),
          SoftButton(_playing ? 'Pause' : (_i >= f.length - 1 ? 'Play again' : 'Play'),
              onTap: _playing ? _pause : _play),
        ],
        Text('Only the family can watch it. Nothing is saved on this phone.', style: body(12, color: C.muted)),
      ],
    );
  }
}

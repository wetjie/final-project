import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'live.dart' show live;
import 'profile_screens.dart';
import 'sample_data.dart';
import 'snapshot.dart';
import 'tokens.dart';
import 'walk_player.dart';
import 'walk_screens.dart';
import 'widgets.dart';

(Color, Color, Color, IconData) alertStyle(AlertKind k) => switch (k) {
  AlertKind.check => (C.red, C.redTint, const Color(0xFF5A1410), Icons.person_rounded),
  AlertKind.look => (C.yellow, C.yellowTint, C.yellowDeep, Icons.priority_high_rounded),
  AlertKind.camera => (C.grey, C.greyTint, C.greyInk, Icons.videocam_off_outlined),
  AlertKind.cameraBack => (C.teal, C.tealTint, Colors.white, Icons.videocam_outlined), // white: 3:1 on the circle (7 Dec)
  AlertKind.info => (C.link, C.skyTint, Colors.white, Icons.insights_rounded),
};

/// How many alerts the list shows at first, and how many more each "More" adds (owner, 6 Dec 2026).
const alertsPage = 15;

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  int _shown = alertsPage;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(listenable: demo, builder: (context, _) => _list());
  }

  Widget _list() {
    final everything = demo.alerts;
    final all = everything.take(_shown).toList();
    return AppPage(
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(child: Text('Notifications', style: head(26, color: C.violet))),
            if (everything.any((a) => a.unread)) ChipBtn('Mark all read', onTap: demo.markAllRead),
          ],
        ),
        // nothing yet: say so rather than a blank page (docs/app-issues.md U63)
        if (everything.isEmpty)
          CardBox(child: Text('No notifications yet', style: body(14, color: C.inkSoft))),
        // one header and card per day, newest first (docs/app-issues.md U7)
        for (final group in {for (final a in all) a.group})
          Section(
            group,
            child: RowsCard(rows: [for (final a in all.where((a) => a.group == group)) _AlertRow(a)]),
          ),
        if (everything.length > all.length)
          Center(child: ChipBtn('More', onTap: () => setState(() => _shown += alertsPage))),
      ],
    );
  }
}

class _AlertRow extends StatelessWidget {
  const _AlertRow(this.a);
  final AlertItem a;

  @override
  Widget build(BuildContext context) {
    final (circle, _, icon, glyph) = alertStyle(a.kind);
    final unread = a.unread && !demo.read.contains(a.id);
    final done = demo.checked.contains(a.id);
    void open() => go(context, AlertDetailScreen(a));
    return Column(
      children: [
        InkWell(
          onTap: open,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
            child: Row(
              children: [
                IconBox(glyph, bg: circle, color: icon, size: 40, round: true),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Flexible(
                            child: Text(
                              say(a.title),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: head(15, weight: unread ? FontWeight.w800 : FontWeight.w600),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Text(a.when, style: body(12, color: C.muted)),
                        ],
                      ),
                      Text(a.line, maxLines: 2, overflow: TextOverflow.ellipsis, style: body(13, color: C.muted)),
                    ],
                  ),
                ),
                if (done) const Pill('Checked', color: C.greenInk, bg: C.greenTint),
                if (unread)
                  Semantics(
                    label: 'Unread',
                    child: Container(
                      width: 9,
                      height: 9,
                      decoration: const BoxDecoration(color: Color(0xFF6A5BD6), shape: BoxShape.circle),
                    ),
                  ),
              ],
            ),
          ),
        ),
        if (a.recording && demo.clipsOn)
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 12),
            child: Snapshot(height: 130, onTap: open, time: a.walk!),
          ),
      ],
    );
  }
}

class AlertDetailScreen extends StatefulWidget {
  const AlertDetailScreen(this.a, {super.key});
  final AlertItem a;

  @override
  State<AlertDetailScreen> createState() => _AlertDetailScreenState();
}

class _AlertDetailScreenState extends State<AlertDetailScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => demo.markRead(widget.a.id));
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(listenable: demo, builder: (context, _) => _page(context));
  }

  Widget _page(BuildContext context) {
    final a = widget.a;
    final (circle, tint, icon, glyph) = alertStyle(a.kind);
    final (ink, soft) = switch (a.kind) {
      AlertKind.check => (C.redInk, C.redSoft),
      AlertKind.look => (C.yellowInk, C.yellowInk),
      AlertKind.camera => (C.greyInk, C.greySoft),
      AlertKind.cameraBack => (C.greenInk, C.greenInk),
      AlertKind.info => (C.ink, C.inkSoft),
    };
    final when = a.group == 'Today' || a.group == 'Yesterday' ? '${a.group}, ${a.when}' : a.when;
    final done = demo.checked.contains(a.id);
    return SubPage(
      title: when,
      small: true,
      children: [
        Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(color: tint, borderRadius: BorderRadius.circular(18)),
          child: Row(
            children: [
              IconBox(glyph, bg: circle, color: icon, size: 56, round: true),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(say(a.title), style: head(22, color: ink)),
                    Text(a.text, style: body(14, color: soft)),
                  ],
                ),
              ),
            ],
          ),
        ),
        if (a.kind == AlertKind.check) ...[
          // the picture that raised a live fall alert, in the app only (owner's option A, 5 Dec 2026)
          if (a.snapshot && live != null) AlertSnapshot(load: () => live!.alertSnapshot(a.id)),
          _recording(context, a),
          // a fall alert has no sway numbers: no sway card (the sample shows its picture)
          if (!demo.live || a.swayNote != null) _SwayCard(a),
        ],
        CardBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('What to do', style: head(17, weight: FontWeight.w700)),
              const SizedBox(height: 10),
              Text(say(switch (a.kind) {
                AlertKind.check => 'Call or visit him and ask how he feels.',
                AlertKind.look => 'Ask him how he is feeling today.',
                AlertKind.camera => 'Check that the camera is plugged in and the Wi-Fi is on.',
                AlertKind.cameraBack => 'Nothing to do: walks are watched again.',
                AlertKind.info => "Nothing to do. This is the day's result, for your information.",
              }), style: body(14)),
              if (a.kind == AlertKind.check || a.kind == AlertKind.look) ...[
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(color: C.redTint, borderRadius: BorderRadius.circular(14)),
                  child: Row(
                    children: [
                      const Icon(Icons.call_outlined, size: 18, color: C.redSoft),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'Face drooping, arm weakness or slurred speech: call 999 now.',
                          style: body(13, color: C.redSoft),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  'This is not a diagnosis. The app cannot detect a stroke, and its fall alert can miss falls.',
                  style: body(12, color: C.muted),
                ),
              ],
            ],
          ),
        ),
        switch (a.kind) {
          AlertKind.check when done => Container(
            height: 52,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: C.greenTint, borderRadius: BorderRadius.circular(16)),
            child: Text(say('You checked on him'), style: head(16, weight: FontWeight.w700, color: C.greenInk)),
          ),
          AlertKind.check => SoftButton(
            say("I checked, he's fine"),
            icon: Icons.check_rounded,
            onTap: () {
              demo.check(a.id);
              Navigator.pop(context);
            },
          ),
          AlertKind.look => SoftButton('See the walks', onTap: () => go(context, const WalksScreen())),
          AlertKind.camera => SoftButton('Get the camera back', onTap: () => go(context, const CameraHelpScreen())),
          AlertKind.cameraBack => SoftButton('Close', onTap: () => Navigator.pop(context)),
          AlertKind.info => SoftButton('See the walks', onTap: () => go(context, const WalksScreen())),
        },
      ],
    );
  }

  Widget _recording(BuildContext context, AlertItem a) {
    final sid = a.sessionId;
    if (demo.live) {
      // the walk behind the alert, as the camera filmed it, to see whether he is all right (owner, 23 Nov 2026)
      if (sid == null) {
        return CardBox(child: Text(a.live
            ? 'The video will appear here once the camera has uploaded the walk, usually within 1-2 minutes.'
            : 'No recording belongs to this alert.', style: body(14, color: C.inkSoft)));
      }
      return CardBox(
        child: Row(
          children: [
            const IconBox(Icons.play_circle_outline_rounded, bg: C.redTint, color: C.redInk),
            const SizedBox(width: 12),
            Expanded(child: Text('Watch the walk to see whether he is all right.', style: body(14, color: C.inkSoft))),
            ChipBtn('Watch', arrow: true, onTap: () => go(
              context,
              WalkPlayerScreen(title: 'Walk at ${a.when}', load: () => live!.walkFrames(sid)),
            )),
          ],
        ),
      );
    }
    if (!a.recording) {
      return CardBox(child: Text('This recording was deleted after 7 days.', style: body(14, color: C.inkSoft)));
    }
    if (!demo.clipsOn) {
      return CardBox(
        child: Row(
          children: [
            Expanded(child: Text('Alert recordings are off.', style: body(14, color: C.inkSoft))),
            ChipBtn('Settings', arrow: true, onTap: () => go(context, const SettingsScreen())),
          ],
        ),
      );
    }
    return CardBox(
      padding: const EdgeInsets.all(12),
      child: Column(
        children: [
          Snapshot(height: 180, time: a.walk!, onTap: () => go(context, RecordingScreen(time: a.walk!))),
          const SizedBox(height: 10),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Flexible(child: Text('Recording of the ${a.walk} walk', style: body(12, color: C.muted))),
                const SizedBox(width: 8),
                Text('Deleted after 7 days', style: body(12, color: C.muted)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// A stand-in player: a placeholder corridor, not a real video. Real clips arrive with the server.
class RecordingScreen extends StatefulWidget {
  const RecordingScreen({super.key, required this.time});
  final String time;

  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> with SingleTickerProviderStateMixin {
  late final _play = steadyController(const Duration(seconds: 12), this)..forward();

  @override
  void dispose() {
    _play.dispose();
    super.dispose();
  }

  String _clock(double t) => '0:${(t * 12).floor().toString().padLeft(2, '0')}';

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: '${widget.time} walk',
      children: [
        CardBox(
          padding: const EdgeInsets.all(12),
          child: AnimatedBuilder(
            animation: _play,
            builder: (context, _) => Column(
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(14),
                  child: SizedBox(
                    height: 220,
                    width: double.infinity,
                    child: CustomPaint(painter: Corridor(walk: _play.value)),
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    IconButton(
                      tooltip: _play.isAnimating ? 'Pause' : 'Play',
                      color: C.violetText,
                      icon: Icon(_play.isAnimating ? Icons.pause_rounded : Icons.play_arrow_rounded),
                      onPressed: () {
                        if (_play.isAnimating) {
                          _play.stop();
                        } else {
                          _play.forward(from: _play.isCompleted ? 0 : null);
                        }
                        setState(() {});
                      },
                    ),
                    Expanded(
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(3),
                        child: LinearProgressIndicator(
                          value: _play.value,
                          minHeight: 6,
                          backgroundColor: const Color(0xFFE3DDF6),
                          color: const Color(0xFF8E7BE6),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Text(_clock(_play.value), style: body(12, color: C.muted)),
                  ],
                ),
              ],
            ),
          ),
        ),
        Text('Placeholder picture. The real recording plays here.', style: body(12, color: C.muted)),
      ],
    );
  }
}

class _SwayCard extends StatelessWidget {
  const _SwayCard(this.a);
  final AlertItem a;

  @override
  Widget build(BuildContext context) {
    return CardBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Sideways sway', style: head(17, weight: FontWeight.w700)),
          // the connected app leads with the sentence; the numbers below are the sway check's (U24)
          if (a.swayNote != null) ...[
            const SizedBox(height: 8),
            Text(say(a.swayNote!), style: body(14, weight: FontWeight.w600)),
          ],
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(a.swayNote == null ? 'This walk' : 'Sway check, this walk', style: body(12, color: C.muted)),
                  Text(a.sway, style: head(a.swayNote == null ? 28 : 18, color: C.redInk)),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(a.swayNote == null ? say('His usual') : 'His highest before', style: body(12, color: C.muted)),
                  Text(a.swayNote == null ? a.swayUsual : a.swayUsual.replaceFirst('up to ', ''),
                      style: head(a.swayNote == null ? 20 : 18, weight: FontWeight.w700)),
                ],
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (a.swayNote == null) // the sample picture; the connected app shows the real numbers above
          LayoutBuilder(
            builder: (context, box) => Semantics(
              image: true,
              label: say('This walk is far above his usual range'),
              child: SizedBox(
                height: 20,
                child: Stack(
                  alignment: Alignment.centerLeft,
                  children: [
                    Container(
                      height: 12,
                      decoration: BoxDecoration(color: const Color(0xFFE9EEF2), borderRadius: BorderRadius.circular(6)),
                    ),
                    Positioned(
                      left: box.maxWidth * 0.32,
                      width: box.maxWidth * 0.15,
                      height: 12,
                      child: Container(
                        decoration: BoxDecoration(color: const Color(0xFFBFE3DC), borderRadius: BorderRadius.circular(6)),
                      ),
                    ),
                    Positioned(
                      left: box.maxWidth * 0.86,
                      width: 5,
                      height: 20,
                      child: Container(
                        decoration: BoxDecoration(color: C.redDot, borderRadius: BorderRadius.circular(3)),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class CameraHelpScreen extends StatelessWidget {
  const CameraHelpScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const InfoScreen(
      title: 'Get the camera back',
      lines: [
        '1. Check the camera has power.',
        '2. Check the Wi-Fi at home is on.',
        '3. Unplug the camera and plug it back in.',
      ],
    );
  }
}

/// The frame that raised a live fall alert, loaded signed in (docs/live-fall-protocol.md LF-08).
class AlertSnapshot extends StatelessWidget {
  const AlertSnapshot({super.key, required this.load});
  final Future<Uint8List?> Function() load;

  @override
  Widget build(BuildContext context) {
    return CardBox(
      padding: const EdgeInsets.all(8),
      child: FutureBuilder<Uint8List?>(
        future: load(),
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const SizedBox(height: 160, child: Center(child: CircularProgressIndicator(strokeWidth: 2.4)));
          }
          final bytes = snap.data;
          if (bytes == null) {
            return Padding(
              padding: const EdgeInsets.all(8),
              child: Text('The picture is no longer kept.', style: body(14, color: C.inkSoft)),
            );
          }
          return ClipRRect(
            borderRadius: BorderRadius.circular(14),
            child: Image.memory(bytes, fit: BoxFit.contain, semanticLabel: 'Picture when the fall was seen'),
          );
        },
      ),
    );
  }
}

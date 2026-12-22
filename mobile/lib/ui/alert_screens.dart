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
import 'language.dart';

(Color, Color, Color, IconData) alertStyle(AlertKind k) => switch (k) {
  AlertKind.check => (C.red, C.redTint, const Color(0xFF5A1410), Icons.person_rounded),
  AlertKind.look => (C.yellow, C.yellowTint, C.yellowDeep, Icons.priority_high_rounded),
  AlertKind.camera => (C.grey, C.greyTint, C.greyInk, Icons.videocam_off_outlined),
  AlertKind.cameraBack => (C.teal, C.tealTint, Colors.white, Icons.videocam_outlined), // white: 3:1 on the circle (7 Dec)
  AlertKind.info => (C.link, C.skyTint, Colors.white, Icons.insights_rounded),
};

/// How many alerts the list shows at first, and how many more each tr.more adds (owner, 6 Dec 2026).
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
            Expanded(child: Text(tr.notifications, style: head(26, color: C.violet))),
            if (everything.any((a) => a.unread)) ChipBtn(tr.markAllRead, onTap: demo.markAllRead),
          ],
        ),
        // nothing yet: say so rather than a blank page (docs/app-issues.md U63)
        if (everything.isEmpty)
          CardBox(child: Text(tr.noNotificationsYet, style: body(14, color: C.inkSoft))),
        // one header and card per day, newest first (docs/app-issues.md U7)
        for (final group in {for (final a in all) a.group})
          Section(
            groupText(group),
            child: RowsCard(rows: [for (final a in all.where((a) => a.group == group)) _AlertRow(a)]),
          ),
        if (everything.length > all.length)
          Center(child: ChipBtn(tr.more, onTap: () => setState(() => _shown += alertsPage))),
      ],
    );
  }
}

class _AlertRow extends StatelessWidget {
  const _AlertRow(this.a);
  final AlertItem a;

  @override
  Widget build(BuildContext context) {
    final done = demo.checked.contains(a.id);
    // a checked alert is grey, not red; checked is not green either: green means nothing flagged (U76)
    final (circle, _, icon, glyph) = done ? (C.grey, C.greyTint, C.greyInk, alertStyle(a.kind).$4) : alertStyle(a.kind);
    final unread = a.unread && !demo.read.contains(a.id);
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
                if (done) Pill(tr.checked, color: C.greyInk, bg: C.greyTint),
                if (unread)
                  Semantics(
                    label: tr.unread,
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
    final when = a.group == 'Today' || a.group == 'Yesterday' ? tr.groupAndTime(groupText(a.group), a.when) : a.when;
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
              Text(tr.whatToDo, style: head(17, weight: FontWeight.w700)),
              const SizedBox(height: 10),
              Text(say(switch (a.kind) {
                AlertKind.check when a.fall => tr.fallWhatToDo, // fall advice, not stroke (U78)
                AlertKind.check => tr.callOrVisitHimAndAsk,
                AlertKind.look => tr.askHimHowHeIsFeeling,
                AlertKind.camera => tr.checkThatTheCameraIsPlugged,
                AlertKind.cameraBack => tr.nothingToDoWalksAreWatched,
                AlertKind.info => tr.nothingToDoThisIsThe,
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
                          a.fall ? say(tr.fallCall999) : tr.faceDroopingArmWeaknessOrSlurred,
                          style: body(13, color: C.redSoft),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  tr.thisIsNotADiagnosisThe,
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
            decoration: BoxDecoration(color: C.greyTint, borderRadius: BorderRadius.circular(16)),
            child: Text(say(tr.youCheckedOnHim), style: head(16, weight: FontWeight.w700, color: C.greyInk)),
          ),
          AlertKind.check => SoftButton(
            say(tr.iCheckedHeSFine),
            icon: Icons.check_rounded,
            onTap: () {
              demo.check(a.id);
              Navigator.pop(context);
            },
          ),
          AlertKind.look => SoftButton(tr.seeTheWalks, onTap: () => go(context, const WalksScreen())),
          AlertKind.camera => SoftButton(tr.getTheCameraBack, onTap: () => go(context, const CameraHelpScreen())),
          AlertKind.cameraBack => SoftButton(tr.close, onTap: () => Navigator.pop(context)),
          AlertKind.info => SoftButton(tr.seeTheWalks, onTap: () => go(context, const WalksScreen())),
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
            ? tr.theVideoWillAppearHereOnce
            : tr.noRecordingBelongsToThisAlert, style: body(14, color: C.inkSoft)));
      }
      return CardBox(
        child: Row(
          children: [
            const IconBox(Icons.play_circle_outline_rounded, bg: C.redTint, color: C.redInk),
            const SizedBox(width: 12),
            Expanded(child: Text(say(tr.watchTheWalkToSeeWhether), style: body(14, color: C.inkSoft))),
            ChipBtn(tr.watch, arrow: true, onTap: () => go(
              context,
              WalkPlayerScreen(title: tr.walkAt(a.when), load: () => live!.walkFrames(sid)),
            )),
          ],
        ),
      );
    }
    if (!a.recording) {
      return CardBox(child: Text(tr.thisRecordingWasDeletedAfter7, style: body(14, color: C.inkSoft)));
    }
    if (!demo.clipsOn) {
      return CardBox(
        child: Row(
          children: [
            Expanded(child: Text(tr.alertRecordingsAreOff, style: body(14, color: C.inkSoft))),
            ChipBtn(tr.settings, arrow: true, onTap: () => go(context, const SettingsScreen())),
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
                Flexible(child: Text(tr.recordingOfWalk('${a.walk}'), style: body(12, color: C.muted))),
                const SizedBox(width: 8),
                Text(tr.deletedAfter7Days, style: body(12, color: C.muted)),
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
      title: tr.timeWalk(widget.time),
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
                      tooltip: _play.isAnimating ? tr.pause : tr.play,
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
        Text(tr.placeholderPictureTheRealRecordingPlays, style: body(12, color: C.muted)),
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
          Text(tr.sidewaysSway, style: head(17, weight: FontWeight.w700)),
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
                  Text(a.swayNote == null ? tr.thisWalk : tr.swayCheckThisWalk, style: body(12, color: C.muted)),
                  Text(a.sway, style: head(a.swayNote == null ? 28 : 18, color: C.redInk)),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(a.swayNote == null ? say(tr.hisUsual) : say(tr.hisHighestBefore), style: body(12, color: C.muted)),
                  Text(a.swayNote == null ? a.swayUsual : a.swayUsual.replaceFirst(RegExp(r'^(up to |最高 )'), ''),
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
              label: say(tr.thisWalkIsFarAboveHis),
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
    return InfoScreen(
      title: tr.getTheCameraBack,
      lines: [
        tr.t1CheckTheCameraHasPower,
        tr.t2CheckTheWiFiAt,
        tr.t3UnplugTheCameraAndPlug,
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
              child: Text(tr.thePictureIsNoLongerKept, style: body(14, color: C.inkSoft)),
            );
          }
          return ClipRRect(
            borderRadius: BorderRadius.circular(14),
            child: Image.memory(bytes, fit: BoxFit.contain, semanticLabel: tr.pictureWhenTheFallWasSeen),
          );
        },
      ),
    );
  }
}

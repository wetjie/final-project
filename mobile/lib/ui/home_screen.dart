import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import 'alert_screens.dart';
import 'live.dart' show live;
import 'profile_screens.dart';
import 'sample_data.dart';
import 'snapshot.dart';
import 'tokens.dart';
import 'walk_screens.dart';
import 'widgets.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(listenable: demo, builder: (context, _) => _page(context));
  }

  Widget _page(BuildContext context) {
    if (demo.needsSetup) {
      return AppPage(top: 8, children: [_header(context), const _Setup(), const _AboutLine()]);
    }
    final state = demo.home;
    final checked = demo.redChecked;
    return AppPage(
      top: 8,
      children: [
        _header(context),
        if (demo.cachedAt case final at?) // from last time until the server has answered (docs/mobile-performance.md)
          Row(
            children: [
              Icon(demo.updateFailed ? Icons.cloud_off_rounded : Icons.sync_rounded, size: 15, color: C.muted),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  keptDataText(at, DateTime.now(), failed: demo.updateFailed),
                  style: body(12, color: C.muted),
                ),
              ),
            ],
          ),
        // on a past day the card below is still about now: say so (docs/app-issues.md U34)
        if (!demo.homeIsToday) Text('Right now', style: body(13, weight: FontWeight.w700, color: C.muted)),
        // the banner cross-fades and the page below eases to its new height
        AnimatedSize(
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOutCubic,
          alignment: Alignment.topCenter,
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 240),
            layoutBuilder: (current, previous) => Stack(
              alignment: Alignment.topCenter,
              children: [...previous, ?current],
            ),
            child: KeyedSubtree(key: ValueKey('$state $checked ${demo.clipsOn}'), child: _banner(context, state)),
          ),
        ),
        _Week(state),
        _TodayWalks(state),
        _Assessment(state, checked),
        state == HomeState.red
            ? Center(
                child: Text('Not a diagnosis. Face, arm or speech problems: call 999.', style: body(12, color: C.muted)),
              )
            : const _AboutLine(),
      ],
    );
  }

  Widget _banner(BuildContext context, HomeState state) => switch (state) {
    HomeState.green => _Banner(
      icon: Icons.check_rounded,
      iconColor: const Color(0xFF0F3B1E),
      circle: C.green,
      bg: C.greenTint,
      title: 'No alert today',
      titleColor: C.greenInk,
      text: demo.cameraOnText(DateTime.now()),
      textColor: C.greenSoft,
    ),
    HomeState.yellow => Tap(
      onTap: () => go(context, AlertDetailScreen(demo.banner ?? demo.alert('today-look'))),
      child: _Banner(
        icon: Icons.priority_high_rounded,
        iconColor: C.yellowDeep,
        circle: C.yellow,
        bg: C.yellowTint,
        title: 'Alert',
        titleColor: C.yellowInk,
        text: demo.banner?.text ?? 'Walking slower than usual today',
        textColor: C.yellowInk,
        chevron: true,
      ),
    ),
    HomeState.red => _RedBanner(checked: demo.redChecked, clips: demo.clipsOn),
    HomeState.grey => const _CameraOff(),
  };

  Widget _header(BuildContext context) {
    return Row(
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(10),
          child: Container(
            width: 36,
            height: 36,
            color: Colors.white,
            child: Image.asset('assets/images/logo_full.png', semanticLabel: 'GaitSafe AI logo'),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text.rich(
            TextSpan(
              text: 'GaitSafe ',
              style: head(20, color: C.brand),
              children: [TextSpan(text: 'AI', style: head(20, color: C.teal))],
            ),
          ),
        ),
        if (!demo.needsSetup)
          DateButton(date: demo.live ? demo.homeDay : 'Fri 30 Oct', onTap: () => showPastDays(context)),
      ],
    );
  }
}

class _AboutLine extends StatelessWidget {
  const _AboutLine();

  @override
  Widget build(BuildContext context) => Center(
    child: Tap(
      onTap: () => go(context, const AboutScreen()),
      child: Text.rich(
        TextSpan(
          text: 'Not a diagnosis. ',
          style: body(12, color: C.muted),
          children: [TextSpan(text: 'About', style: body(12, color: C.brand))],
        ),
      ),
    ),
  );
}

/// Home before setup: the two steps, each done or to do (docs/app-issues.md U59).
class _Setup extends StatelessWidget {
  const _Setup();

  @override
  Widget build(BuildContext context) {
    final person = !demo.needsPerson;
    Widget done() => const Icon(Icons.check_circle_rounded, color: C.green, size: 22);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Set up GaitSafe', style: head(20, weight: FontWeight.w700)),
        const SizedBox(height: 4),
        Text('Walks are watched once both steps are done.', style: body(14, color: C.inkSoft)),
        const SizedBox(height: 12),
        RowsCard(
          rows: [
            RowTile(
              leading: const IconBox(Icons.elderly_rounded, bg: C.tealTint, color: C.teal),
              title: person ? demo.elderName : 'Add the person you look after',
              trailing: person ? done() : null,
              chevron: !person,
              onTap: person ? null : () => go(context, const EditElderScreen()),
            ),
            RowTile(
              leading: const IconBox(Icons.videocam_outlined, bg: C.lilac, color: C.violetLink),
              title: 'Add a camera',
              subtitle: person ? null : 'After the person is added',
              color: person ? C.ink : C.muted,
              chevron: person,
              onTap: person ? () => go(context, const AddCameraScreen()) : null,
            ),
          ],
        ),
      ],
    );
  }
}

/// The sheet behind every date button. On Home the connected app shows that day's assessment; otherwise
/// choosing a day opens its walks. The day on show ([shown], else Home's day) is the bold row (docs/app-issues.md U55).
void showPastDays(BuildContext context, {bool replace = false, String? shown}) {
  final current = (shown ?? demo.homeDay).replaceFirst('Today, ', '');
  void open(BuildContext sheet, String date) {
    Navigator.pop(sheet);
    if (demo.live && !replace) return demo.selectDay(date.replaceFirst('Today, ', ''));
    final page = WalksScreen(date: date.replaceFirst('Today, ', ''));
    if (replace) {
      Navigator.pushReplacement(context, SmoothRoute<void>(page));
    } else {
      go(context, page);
    }
  }

  showModalBottomSheet<void>(
    context: context,
    backgroundColor: Colors.white,
    shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
    builder: (sheet) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 6, 12, 6),
              child: Text('Past days', style: head(16, weight: FontWeight.w700)),
            ),
            for (final d in demo.days.take(7))
              DayTile(d,
                  summary: say(d.homeSummary),
                  bold: d.date.replaceFirst('Today, ', '') == current,
                  onTap: () => open(sheet, d.date)),
            Center(
              child: TextButton(
                onPressed: () async {
                  final picked = await showDatePicker(
                    context: sheet,
                    initialDate: demo.live ? DateTime.now() : DateTime(2026, 10, 30),
                    firstDate: DateTime(2026, 1, 1),
                    lastDate: demo.live ? DateTime.now() : DateTime(2026, 10, 30),
                  );
                  if (picked != null && sheet.mounted) open(sheet, DateFormat('EEE d MMM').format(picked));
                },
                child: Text('Pick another date', style: body(14, weight: FontWeight.w600, color: C.link)),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class DateButton extends StatelessWidget {
  const DateButton({super.key, required this.onTap, this.date = 'Fri 30 Oct'});
  final VoidCallback onTap;
  final String date;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: '$date, show past days',
      child: Tap(
        onTap: onTap,
        child: Container(
          height: 32,
          padding: const EdgeInsets.fromLTRB(10, 0, 8, 0),
          decoration: BoxDecoration(
            color: Colors.white,
            border: Border.all(color: C.line),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(date, style: body(12, weight: FontWeight.w700, color: C.brand)),
              const SizedBox(width: 4),
              const Icon(Icons.keyboard_arrow_down_rounded, size: 16, color: C.brand),
            ],
          ),
        ),
      ),
    );
  }
}

class DayTile extends StatelessWidget {
  const DayTile(this.day, {super.key, required this.summary, required this.onTap, this.bold = false});
  final DayRow day;
  final String summary;
  final VoidCallback onTap;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
        child: Row(
          children: [
            Container(
              width: 12,
              height: 12,
              decoration: BoxDecoration(color: dayColor(day.day), shape: BoxShape.circle),
            ),
            const SizedBox(width: 12),
            Expanded(child: Text(day.date, style: body(14, weight: bold ? FontWeight.w700 : FontWeight.w500))),
            const SizedBox(width: 8),
            Text(summary, style: body(12, color: C.muted)),
          ],
        ),
      ),
    );
  }
}

class _Banner extends StatelessWidget {
  const _Banner({
    required this.icon,
    required this.iconColor,
    required this.circle,
    required this.bg,
    required this.title,
    required this.titleColor,
    required this.text,
    required this.textColor,
    this.chevron = false,
    this.below,
  });
  final IconData icon;
  final Color iconColor;
  final Color circle;
  final Color bg;
  final String title;
  final Color titleColor;
  final String text;
  final Color textColor;
  final bool chevron;
  final Widget? below;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(16)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(color: circle, shape: BoxShape.circle),
                child: Icon(icon, color: iconColor, size: 26),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: head(18, color: titleColor)),
                    Text(text, style: body(13, color: textColor)),
                  ],
                ),
              ),
              if (chevron) Icon(Icons.chevron_right_rounded, color: textColor),
            ],
          ),
          if (below != null) ...[const SizedBox(height: 12), below!],
        ],
      ),
    );
  }
}

class _RedBanner extends StatelessWidget {
  const _RedBanner({required this.checked, required this.clips});
  final bool checked;
  final bool clips;

  @override
  Widget build(BuildContext context) {
    if (checked) {
      return _Banner(
        icon: Icons.check_rounded,
        iconColor: const Color(0xFF0F3B1E),
        circle: C.green,
        bg: C.greenTint,
        title: say('You checked on him'),
        titleColor: C.greenInk,
        text: demo.banner?.text ?? 'Big sway on the 10:42 walk',
        textColor: C.greenSoft,
      );
    }
    final alert = demo.banner ?? demo.alert('today-red');
    void open() => go(context, AlertDetailScreen(alert));
    return _Banner(
      icon: Icons.person_rounded,
      iconColor: const Color(0xFF5A1410),
      circle: C.red,
      bg: C.redTint,
      title: say('Check on him'),
      titleColor: C.redInk,
      text: demo.banner?.text ?? 'Big sway on the 10:42 walk',
      textColor: C.redSoft,
      below: Column(
        children: [
          // real data: the alert's own picture if it has one, never the sample drawing (owner, 6 Dec 2026)
          if (demo.live) ...[
            if (alert.snapshot && live != null) ...[
              AlertSnapshot(load: () => live!.alertSnapshot(alert.id)),
              const SizedBox(height: 10),
            ],
          ] else if (clips) ...[Snapshot(height: 150, onTap: open), const SizedBox(height: 10)],
          Row(
            children: [
              Expanded(child: _RedAction(clips ? 'View recording' : 'Open alert', filled: true, onTap: open)),
              const SizedBox(width: 10),
              Expanded(child: _RedAction(say("He's fine"), onTap: () => demo.check(demo.bannerId))),
            ],
          ),
        ],
      ),
    );
  }
}

class _RedAction extends StatelessWidget {
  const _RedAction(this.text, {required this.onTap, this.filled = false});
  final String text;
  final VoidCallback onTap;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    return Tap(
      onTap: onTap,
      child: Container(
        height: 42,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          gradient: filled ? softGradient : null,
          color: filled ? null : Colors.white,
          borderRadius: BorderRadius.circular(14),
        ),
        child: Text(text, style: body(14, weight: FontWeight.w700, color: filled ? C.violet : C.redInk)),
      ),
    );
  }
}

class _CameraOff extends StatelessWidget {
  const _CameraOff();

  @override
  Widget build(BuildContext context) {
    return _Banner(
      icon: Icons.videocam_off_outlined,
      iconColor: C.greyInk,
      circle: C.grey,
      bg: C.greyTint,
      title: 'Camera off',
      titleColor: C.greyInk,
      text: demo.cameraOffText(DateTime.now()),
      textColor: C.greySoft,
      below: Align(
        alignment: Alignment.centerLeft,
        child: ChipBtn('Get the camera back', arrow: true, onTap: () => go(context, const CameraHelpScreen())),
      ),
    );
  }
}

/// This week's words from its days, not from today's unread alerts (docs/app-issues.md U5): (chip, line, tone).
(String, String, HomeState) weekSummary(Iterable<Day> days) {
  final check = days.where((d) => d == Day.check).length;
  final look = days.where((d) => d == Day.look).length;
  String n(int k, String what) => '$k ${k == 1 ? 'day' : 'days'} $what';
  if (check > 0) return (n(check, say('to check on him')), 'Big sway this week', HomeState.red);
  if (look > 0) return (n(look, 'to look at'), 'Walking change this week', HomeState.yellow);
  return ('No alert', 'No alert this week', HomeState.green);
}

class _Week extends StatelessWidget {
  const _Week(this.state);
  final HomeState state;

  @override
  Widget build(BuildContext context) {
    final days = demo.days.take(7).map((d) => d.day).toList().reversed.toList();
    final count = days.where((d) => d == Day.clear).length;
    final (String chip, String line, HomeState tone) = demo.live
        ? weekSummary(days)
        : switch (state) {
            HomeState.yellow => ('1 day to look at', 'Pace lower than usual today', HomeState.yellow),
            HomeState.red => ('1 walk to check', 'Big sway today', HomeState.red),
            _ => ('No alert', 'No walking change this week', HomeState.green),
          };
    final (ink, tint) = switch (tone) {
      HomeState.yellow => (C.yellowInk, C.yellowTint),
      HomeState.red => (C.redInk, C.redTint),
      _ => (C.greenInk, C.greenTint),
    };
    return Tap(
      onTap: () => showPastDays(context), // the card opens the past days (owner, 30 Nov 2026: it did nothing)
      child: CardBox(
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('This week', style: head(13, color: C.brand)),
                    const SizedBox(height: 8),
                    Pill(chip, color: ink, bg: tint, size: 13, radius: 10),
                    const SizedBox(height: 8),
                    Text(line, style: body(13)),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Semantics(
                image: true,
                label: 'No alert on $count of the last 7 days',
                child: SizedBox(
                  width: 80,
                  height: 80,
                  child: CustomPaint(
                    painter: _Ring(days),
                    child: Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text('$count/7', style: head(18)),
                          Text('days', style: body(10, weight: FontWeight.w600, color: C.muted)),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 12,
            children: [
              _legend(C.green, 'nothing flagged'),
              _legend(C.yellow, 'take a look'),
              _legend(C.red, say('check on him')),
              _legend(C.greyLight, 'too few walks'),
            ],
          ),
        ],
      ),
    ),
    );
  }

  Widget _legend(Color c, String text) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(width: 8, height: 8, decoration: BoxDecoration(color: c, shape: BoxShape.circle)),
      const SizedBox(width: 4),
      Text(text, style: body(11, color: C.muted)),
    ],
  );
}

class _Ring extends CustomPainter {
  const _Ring(this.days);
  final List<Day> days;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromCircle(center: size.center(Offset.zero), radius: 32);
    final step = 2 * math.pi / 7;
    final p = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 9;
    for (var i = 0; i < days.length; i++) {
      p.color = days[i] == Day.tooFew ? C.greyLight : dayColor(days[i]);
      canvas.drawArc(rect, -math.pi / 2 + i * step + 0.03, step - 0.06, false, p);
    }
  }

  @override
  bool shouldRepaint(_Ring old) => true;
}

class _TodayWalks extends StatelessWidget {
  const _TodayWalks(this.state);
  final HomeState state;

  @override
  Widget build(BuildContext context) {
    final walks = demo.walksOn(demo.homeDay).reversed.toList(); // oldest first
    return Tap(
      onTap: () => go(context, WalksScreen(date: demo.homeDay)), // the whole card, not only See all (U35)
      child: CardBox(
      padding: const EdgeInsets.all(18),
      child: Column(
        children: [
          Row(
            children: [
              Expanded(child: Text(demo.homeIsToday ? "Today's walks" : 'Walks', style: head(17, weight: FontWeight.w700))),
              Pill('${walks.length} walks', color: const Color(0xFF44474E), bg: C.greyChip),
              const SizedBox(width: 8),
              ChipBtn('See all', arrow: true, onTap: () => go(context, WalksScreen(date: demo.homeDay))),
            ],
          ),
          const SizedBox(height: 12),
          if (demo.live) _DayLine(walks) else LayoutBuilder(
            builder: (context, box) {
              // walks close in time are nudged apart so each stays visible
              var last = -100.0;
              final dots = <Widget>[];
              for (final w in walks) {
                last = math.max(box.maxWidth * w.dayPosition, last + 20);
                dots.add(
                  Positioned(
                    left: last - 8,
                    top: 6,
                    child: Semantics(
                      label: '${w.time} walk',
                      child: Container(
                        width: 16,
                        height: 16,
                        decoration: BoxDecoration(
                          color: switch (w.tag) {
                            WalkTag.noResult => const Color(0xFFA3AEBD),
                            WalkTag.bigSway || WalkTag.fall => C.redDot,
                            _ => w.towards ? C.teal : C.brand,
                          },
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white, width: 2),
                        ),
                      ),
                    ),
                  ),
                );
              }
              return SizedBox(
                height: 28,
                child: Stack(
                  clipBehavior: Clip.none,
                  alignment: Alignment.centerLeft,
                  children: [
                    Container(
                      height: 6,
                      decoration: BoxDecoration(color: const Color(0xFFEEF2F7), borderRadius: BorderRadius.circular(3)),
                    ),
                    Container(
                      width: box.maxWidth * 0.46,
                      height: 6,
                      decoration: BoxDecoration(color: C.blueChipLine, borderRadius: BorderRadius.circular(3)),
                    ),
                    ...dots,
                  ],
                ),
              );
            },
          ),
          const SizedBox(height: 6),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              for (final t in demo.live ? const ['12 am', '6 am', 'Noon', '6 pm', '12 am'] : const ['6 am', 'Noon', '6 pm', 'Midnight'])
                Text(t, style: body(11, color: C.muted)),
            ],
          ),
        ],
      ),
    ),
    );
  }
}

/// The whole day. Walks within half an hour share one dot with their number, however many there are.
class _DayLine extends StatelessWidget {
  const _DayLine(this.walks);
  final List<Walk> walks; // oldest first

  @override
  Widget build(BuildContext context) {
    final groups = <List<Walk>>[];
    for (final w in walks) {
      if (groups.isNotEmpty && w.minutes - groups.last.last.minutes <= 30) {
        groups.last.add(w);
      } else {
        groups.add([w]);
      }
    }
    return LayoutBuilder(
      builder: (context, box) {
        const size = 24.0;
        var last = -size;
        final dots = <Widget>[];
        for (final g in groups) {
          final middle = (g.first.minutes + g.last.minutes) / 2 / 1440;
          final left = math.max(last + size + 2, (box.maxWidth * middle - size / 2).clamp(0.0, box.maxWidth - size));
          last = left.toDouble();
          final color = g.any((w) => w.tag == WalkTag.bigSway || w.tag == WalkTag.fall)
              ? C.redDot
              : g.every((w) => w.tag == WalkTag.noResult)
              ? const Color(0xFFA3AEBD)
              : C.teal;
          dots.add(
            Positioned(
              left: last,
              top: 0,
              child: Semantics(
                label: '${g.length} walks around ${g.first.time}',
                child: Container(
                  width: size,
                  height: size,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    color: color,
                    shape: BoxShape.circle,
                    border: Border.all(color: Colors.white, width: 2),
                  ),
                  child: Text('${g.length}', style: body(10, weight: FontWeight.w700, color: Colors.white)),
                ),
              ),
            ),
          );
        }
        return SizedBox(
          height: 28,
          child: Stack(
            clipBehavior: Clip.hardEdge,
            alignment: Alignment.centerLeft,
            children: [
              Container(
                height: 6,
                decoration: BoxDecoration(color: const Color(0xFFEEF2F7), borderRadius: BorderRadius.circular(3)),
              ),
              ...dots,
            ],
          ),
        );
      },
    );
  }
}

/// The day assessment's pill: today's alert state, or the picked day's own result; a day without an analysed walk
/// never says "No alert" (docs/app-issues.md U33).
(String, Color, Color) assessmentPill(HomeState state, {required bool isToday, Day? day, bool checked = false}) {
  if (isToday && state == HomeState.yellow) return ('Please take a look', C.yellowInk, C.yellowTint);
  if (isToday && state == HomeState.red) {
    return checked ? ('Checked', C.greenInk, C.greenTint) : (say('Check on him'), C.redInk, C.redTint);
  }
  return switch (day) {
    Day.check when !isToday => (say('Check on him'), C.redInk, C.redTint),
    Day.look when !isToday => ('Please take a look', C.yellowInk, C.yellowTint),
    Day.tooFew => ('Too few walks', C.greyInk, C.greyTint),
    _ => ('No alert', const Color(0xFF334E68), const Color(0xFFE8EEF5)),
  };
}

class _Assessment extends StatelessWidget {
  const _Assessment(this.state, this.checked);
  final HomeState state;
  final bool checked;

  @override
  Widget build(BuildContext context) {
    final look = state == HomeState.yellow;
    final red = state == HomeState.red;
    final (pill, ink, tint) = assessmentPill(state, isToday: demo.homeIsToday, day: demo.dayKindOn(demo.homeDay),
        checked: checked);
    return CardBox(
      child: Column(
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  demo.homeIsToday ? "Today's assessment" : 'Day assessment',
                  style: head(17, weight: FontWeight.w700),
                ),
              ),
              Pill(pill, color: ink, bg: tint, size: 13),
            ],
          ),
          if (demo.homeResult != null) ...[
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Text('Walking pattern check: ${demo.homeResult}', style: body(12, color: C.muted)),
            ),
          ],
          const SizedBox(height: 12),
          GridView(
            gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 2,
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              mainAxisExtent: MediaQuery.textScalerOf(context).scale(84),
            ),
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            padding: EdgeInsets.zero,
            children: [
              _Tile(cadence, value: look && !demo.live ? '94' : null, tone: look ? _Tone.yellow : _Tone.plain, flag: look ? Flag.low : Flag.none),
              if (red)
                _Tile(sway, value: demo.live ? null : '0.31', tone: _Tone.red, label: 'Sway', flag: Flag.high)
              else if (demo.live && sway.today != '–')
                _Tile(sway, label: 'Sway') // the day's sway (docs/app-issues.md U15)
              else
                const _NoSway(),
              _Tile(strideTime, value: look && !demo.live ? '1.28' : null, tone: look ? _Tone.yellow : _Tone.plain, flag: look ? Flag.high : Flag.none),
              _Tile(stance),
              if (demo.live) _Tile(stanceRight),
              _Tile(leftRight),
              _Tile(variability),
              _Tile(speed),
              _Tile(strideLength),
              _Tile(stepWidth),
            ],
          ),
        ],
      ),
    );
  }
}

enum _Tone { plain, yellow, red }

class _Tile extends StatelessWidget {
  const _Tile(this.m, {this.value, this.tone = _Tone.plain, this.label, this.flag = Flag.none});
  final Metric m;
  final String? value;
  final _Tone tone;
  final String? label;
  final Flag flag;

  @override
  Widget build(BuildContext context) {
    final (bg, circle, icon, labelC, num, unit) = switch (tone) {
      _Tone.plain => (C.tile, C.tealTint, C.teal, C.muted, C.ink, C.muted),
      _Tone.yellow => (C.yellowTint, C.yellow, const Color(0xFF8A6A1E), C.yellowInk, C.yellowDeep, C.yellowInk),
      _Tone.red => (C.redTint, C.red, C.redInk, C.redSoft, C.redInk, C.redSoft),
    };
    return Tap(
      onTap: () {
        if ((value ?? m.today) != '–') {
          go(context, MetricScreen(m, value: value ?? m.today, flag: flag));
        } else if (m.kind == MetricKind.estimate) {
          toast(context, 'Needs the height and the camera view angle (Profile, Camera), then new walks.');
        } else {
          toast(context, 'No value for this day.');
        }
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(16)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Row(
              children: [
                Container(
                  width: 24,
                  height: 24,
                  decoration: BoxDecoration(color: circle, shape: BoxShape.circle),
                  child: Icon(m.icon, size: 14, color: icon),
                ),
                const SizedBox(width: 7),
                Expanded(
                  child: Text(
                    label ?? m.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: body(12, weight: FontWeight.w600, color: labelC),
                  ),
                ),
              ],
            ),
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: Alignment.centerLeft,
              child: Text.rich(
                TextSpan(
                        children: [
                          ...aboutSpans(m), // small and grey (owner, 30 Nov 2026)
                          TextSpan(text: value ?? m.today, style: head(22, color: num)),if (m.unit.isNotEmpty) TextSpan(text: ' ${m.unit}', style: body(12, color: unit))],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _NoSway extends StatelessWidget {
  const _NoSway();

  @override
  Widget build(BuildContext context) {
    return Tap(
      onTap: () => go(
        context,
        InfoScreen(
          title: 'Sway check',
          lines: [
            say('The sway check compares each walk with his usual sway.'),
            say('It starts once the app has seen enough of his walks. Until then it cannot say anything.'),
          ],
        ),
      ),
      child: Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: BoxDecoration(color: C.tile, borderRadius: BorderRadius.circular(16)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Row(
            children: [
              Container(
                width: 24,
                height: 24,
                decoration: const BoxDecoration(color: Color(0xFFEEF0F3), shape: BoxShape.circle),
                child: const Icon(Icons.swap_horiz_rounded, size: 14, color: C.muted),
              ),
              const SizedBox(width: 7),
              Expanded(
                child: Text(
                  'Sway check',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: body(12, weight: FontWeight.w600, color: C.muted),
                ),
              ),
            ],
          ),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text('Not enough data', style: head(16, weight: FontWeight.w700, color: C.muted)),
          ),
        ],
      ),
      ),
    );
  }
}

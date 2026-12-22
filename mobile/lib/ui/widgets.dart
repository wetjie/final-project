import 'dart:async';

import 'package:flutter/material.dart';

import 'sample_data.dart' show Metric, demo;
import 'tokens.dart';
import 'language.dart';

/// The lilac page with the two soft waves at the top.
class PageBg extends StatelessWidget {
  const PageBg({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: const BoxDecoration(gradient: pageGradient),
      child: Stack(
        children: [
          const Positioned(top: 0, left: 0, right: 0, height: 240, child: CustomPaint(painter: _Waves())),
          Positioned.fill(child: child),
        ],
      ),
    );
  }
}

class _Waves extends CustomPainter {
  const _Waves();

  @override
  void paint(Canvas canvas, Size size) {
    final sx = size.width / 390;
    Path wave(double y0, double c1x, double c1y, double c2x, double c2y, double y1) => Path()
      ..moveTo(0, y0)
      ..cubicTo(c1x * sx, c1y, c2x * sx, c2y, size.width, y1)
      ..lineTo(size.width, 0)
      ..lineTo(0, 0)
      ..close();
    final p = Paint()..color = const Color(0xFF6D4FC2).withValues(alpha: 0.04);
    canvas.drawPath(wave(169, 156, 236, 292, 67, 152), p);
    canvas.drawPath(wave(101, 136, 17, 253, 186, 84), p..color = const Color(0xFF6D4FC2).withValues(alpha: 0.06));
  }

  @override
  bool shouldRepaint(_Waves oldDelegate) => false;
}

/// Set by the connected app: pulling a page down loads the data again.
Future<void> Function()? pullToRefresh;

/// How far (dp) a page must be pulled past its top to refresh on release. Flutter's RefreshIndicator needs a quarter
/// of the page's height (about 200 dp on the test phone); the owner's flicks were 150-200 dp (touch recording,
/// 20 Nov 2026), so most did nothing.
const pullToRefreshDistance = 80.0;

/// A scrolling page on the lilac background.
class AppPage extends StatefulWidget {
  const AppPage({super.key, required this.children, this.top = 12, this.gap = 14});
  final List<Widget> children;
  final double top;
  final double gap;

  @override
  State<AppPage> createState() => _AppPageState();
}

class _AppPageState extends State<AppPage> {
  final _indicator = GlobalKey<RefreshIndicatorState>();
  double _pulled = 0;

  /// Measures a drag past the top; on release after [pullToRefreshDistance] it starts the same refresh the
  /// indicator would (show() switches the indicator to refreshing, so it never starts twice).
  bool _onScroll(ScrollNotification n) {
    if (n.depth != 0 || n.metrics.axis != Axis.vertical) return false;
    if (n is ScrollStartNotification) {
      _pulled = 0;
    } else if (n is OverscrollNotification && n.dragDetails != null && n.overscroll < 0) {
      _pulled -= n.overscroll;
    } else if (n is ScrollEndNotification) {
      if (_pulled >= pullToRefreshDistance) _indicator.currentState?.show();
      _pulled = 0;
    }
    return false;
  }

  @override
  Widget build(BuildContext context) {
    final children = widget.children;
    final top = widget.top;
    final gap = widget.gap;
    final refresh = pullToRefresh;
    final list = ListView(
      physics: refresh == null ? null : const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.fromLTRB(20, top, 20, 24),
      children: [
        for (var i = 0; i < children.length; i++) ...[if (i > 0) SizedBox(height: gap), children[i]],
      ],
    );
    return PageBg(
      child: SafeArea(
        bottom: false,
        child: refresh == null
            ? list
            : RefreshIndicator(
                key: _indicator,
                color: C.brand,
                onRefresh: () async {
                  try {
                    await refresh();
                  } on Exception {
                    if (context.mounted) toast(context, tr.couldNotLoadTryAgain);
                  }
                },
                child: NotificationListener<ScrollNotification>(onNotification: _onScroll, child: list),
              ),
      ),
    );
  }
}

/// A pushed screen: back button and title above the content.
class SubPage extends StatelessWidget {
  const SubPage({super.key, required this.title, required this.children, this.small = false});
  final String title;
  final List<Widget> children;
  final bool small;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: AppPage(
        children: [
          Row(
            children: [
              const BackBtn(),
              const SizedBox(width: 12),
              Expanded(child: Text(title, style: small ? body(14, color: C.violetSoft) : head(24, color: C.violet))),
            ],
          ),
          ...children,
        ],
      ),
    );
  }
}

class BackBtn extends StatelessWidget {
  const BackBtn({super.key});

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: tr.back,
      child: Tap(
        onTap: () => Navigator.pop(context),
        child: Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14)),
          child: const Icon(Icons.chevron_left_rounded, color: C.violetText),
        ),
      ),
    );
  }
}

class CardBox extends StatelessWidget {
  const CardBox({super.key, required this.child, this.padding = const EdgeInsets.all(16)});
  final Widget child;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      clipBehavior: Clip.antiAlias,
      padding: padding,
      decoration: BoxDecoration(
        color: Colors.white,
        border: Border.all(color: C.line),
        borderRadius: BorderRadius.circular(20),
      ),
      child: child,
    );
  }
}

class Pill extends StatelessWidget {
  const Pill(this.text, {super.key, required this.color, required this.bg, this.size = 12, this.radius = 999});
  final String text;
  final Color color;
  final Color bg;
  final double size;
  final double radius;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(radius)),
      child: Text(text, style: body(size, weight: FontWeight.w600, color: color)),
    );
  }
}

/// The small light-blue button ("See all", "Mark all read").
class ChipBtn extends StatelessWidget {
  const ChipBtn(this.text, {super.key, required this.onTap, this.arrow = false});
  final String text;
  final VoidCallback onTap;
  final bool arrow;

  @override
  Widget build(BuildContext context) {
    return Tap(
      onTap: onTap,
      child: Container(
        height: 26,
        padding: const EdgeInsets.symmetric(horizontal: 10),
        decoration: BoxDecoration(
          color: C.blueChip,
          border: Border.all(color: C.blueChipLine),
          borderRadius: BorderRadius.circular(999),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(text, style: body(12, weight: FontWeight.w600, color: C.link)),
            if (arrow) const Icon(Icons.chevron_right_rounded, size: 15, color: C.link),
          ],
        ),
      ),
    );
  }
}

/// The light gradient button. Never a dark solid one.
/// The main button. When [onTap] returns a Future (it waits for the server), the button shows a spinner and ignores
/// more taps until it ends, so the user sees the tap worked (docs/app-issues.md U26).
class SoftButton extends StatefulWidget {
  const SoftButton(this.text, {super.key, required this.onTap, this.icon});
  final String text;
  final FutureOr<void> Function() onTap;
  final IconData? icon;

  @override
  State<SoftButton> createState() => _SoftButtonState();
}

class _SoftButtonState extends State<SoftButton> {
  bool _busy = false;

  Future<void> _tap() async {
    if (_busy) return;
    final result = widget.onTap();
    if (result is! Future) return;
    setState(() => _busy = true);
    try {
      await result;
    } catch (_) {
      // the action reports its own errors; the button only stops waiting
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: _busy ? tr.pleaseWait(widget.text) : null,
      child: Tap(
        onTap: _tap,
        child: Container(
          height: 52,
          alignment: Alignment.center,
          decoration: BoxDecoration(gradient: softGradient, borderRadius: BorderRadius.circular(16)),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_busy) ...[
                const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(strokeWidth: 2.4, color: C.violet),
                ),
                const SizedBox(width: 10),
              ] else if (widget.icon != null) ...[
                Icon(widget.icon, size: 20, color: C.violet),
                const SizedBox(width: 8),
              ],
              Text(widget.text, style: head(16, weight: FontWeight.w700, color: _busy ? C.violetSoft : C.violet)),
            ],
          ),
        ),
      ),
    );
  }
}

class Section extends StatelessWidget {
  const Section(this.title, {super.key, required this.child});
  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: body(13, weight: FontWeight.w700, color: C.violetSoft)),
        const SizedBox(height: 8),
        child,
      ],
    );
  }
}

/// A white card of rows with hairlines between them.
class RowsCard extends StatelessWidget {
  const RowsCard({super.key, required this.rows});
  final List<Widget> rows;

  @override
  Widget build(BuildContext context) {
    return CardBox(
      padding: EdgeInsets.zero,
      child: Column(
        children: [
          for (var i = 0; i < rows.length; i++) ...[
            if (i > 0) const Divider(height: 1, thickness: 1, color: C.divider),
            rows[i],
          ],
        ],
      ),
    );
  }
}

class IconBox extends StatelessWidget {
  const IconBox(this.icon, {super.key, required this.bg, required this.color, this.size = 36, this.round = false});
  final IconData icon;
  final Color bg;
  final Color color;
  final double size;
  final bool round;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(round ? size / 2 : 12)),
      child: Icon(icon, size: size * 0.55, color: color),
    );
  }
}

class RowTile extends StatelessWidget {
  const RowTile({
    super.key,
    required this.leading,
    required this.title,
    this.subtitle,
    this.value,
    this.trailing,
    this.onTap,
    this.color = C.ink,
    this.chevron = true,
  });
  final Widget leading;
  final String title;
  final String? subtitle;
  final String? value;
  final Widget? trailing;
  final VoidCallback? onTap;
  final Color color;
  final bool chevron;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Row(
          children: [
            leading,
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: body(15, weight: FontWeight.w600, color: color)),
                  if (subtitle != null) Text(subtitle!, style: body(12, color: C.muted)),
                ],
              ),
            ),
            if (value != null) ...[Text(value!, style: body(13, color: C.muted)), const SizedBox(width: 6)],
            ?trailing,
            if (trailing == null && chevron && onTap != null)
              const Icon(Icons.chevron_right_rounded, size: 20, color: C.grey),
          ],
        ),
      ),
    );
  }
}

class Toggle extends StatelessWidget {
  const Toggle({super.key, required this.value, required this.onChanged, required this.label});
  final bool value;
  final ValueChanged<bool> onChanged;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      toggled: value,
      label: label,
      child: GestureDetector(
        onTap: () => onChanged(!value),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          width: 48,
          height: 28,
          padding: const EdgeInsets.all(3),
          alignment: value ? Alignment.centerRight : Alignment.centerLeft,
          decoration: BoxDecoration(
            gradient: value ? toggleGradient : null,
            color: value ? null : C.greyLight,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Container(
            width: 22,
            height: 22,
            decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
          ),
        ),
      ),
    );
  }
}

/// The form field: white, rounded, with an icon.
class Field extends StatefulWidget {
  const Field({
    super.key,
    required this.label,
    required this.icon,
    required this.hint,
    this.password = false,
    this.keyboard,
    this.initial,
    this.onChanged,
  });
  final String label;
  final IconData icon;
  final String hint;
  final bool password;
  final TextInputType? keyboard;
  final String? initial;
  final ValueChanged<String>? onChanged;

  @override
  State<Field> createState() => _FieldState();
}

class _FieldState extends State<Field> {
  bool _hidden = true;

  @override
  Widget build(BuildContext context) {
    return FieldShell(
      label: widget.label,
      icon: widget.icon,
      child: Row(
        children: [
          Expanded(
            child: TextFormField(
              initialValue: widget.initial,
              onChanged: widget.onChanged,
              obscureText: widget.password && _hidden,
              keyboardType: widget.keyboard,
              style: body(15),
              decoration: InputDecoration(
                isDense: true,
                border: InputBorder.none,
                hintText: widget.hint,
                hintStyle: body(15, color: const Color(0xFF9A97B0)),
              ),
            ),
          ),
          if (widget.password)
            IconButton(
              tooltip: tr.showPassword,
              icon: Icon(_hidden ? Icons.visibility_outlined : Icons.visibility_off_outlined, size: 20),
              color: C.muted,
              onPressed: () => setState(() => _hidden = !_hidden),
            ),
        ],
      ),
    );
  }
}

class FieldShell extends StatelessWidget {
  const FieldShell({super.key, required this.label, required this.icon, required this.child});
  final String label;
  final IconData icon;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: body(13, weight: FontWeight.w600, color: C.label)),
        const SizedBox(height: 6),
        Container(
          constraints: const BoxConstraints(minHeight: 48),
          padding: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: Colors.white,
            border: Border.all(color: C.fieldLine),
            borderRadius: BorderRadius.circular(14),
          ),
          child: Row(
            children: [
              Icon(icon, size: 19, color: C.violetLink),
              const SizedBox(width: 10),
              Expanded(child: child),
            ],
          ),
        ),
      ],
    );
  }
}

class DropField extends StatefulWidget {
  const DropField({
    super.key,
    required this.label,
    required this.icon,
    required this.hint,
    required this.options,
    this.initial,
    this.onChanged,
    this.show,
  });
  final String label;
  final IconData icon;
  final String hint;
  final List<String> options;
  /// How an option is shown (in the chosen language); the option itself is what is kept.
  final String Function(String)? show;
  final String? initial;
  final ValueChanged<String>? onChanged;

  @override
  State<DropField> createState() => _DropFieldState();
}

class _DropFieldState extends State<DropField> {
  // an empty or unknown starting value shows the hint instead of breaking the menu (e.g. a person with no gender)
  late String? _value = widget.options.contains(widget.initial) ? widget.initial : null;

  @override
  Widget build(BuildContext context) {
    return FieldShell(
      label: widget.label,
      icon: widget.icon,
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          isExpanded: true,
          value: _value,
          hint: Text(widget.hint, style: body(15, color: C.muted)),
          style: body(15),
          dropdownColor: Colors.white,
          items: [for (final o in widget.options) DropdownMenuItem(value: o, child: Text(widget.show?.call(o) ?? o))],
          onChanged: (v) {
            setState(() => _value = v);
            if (v != null) widget.onChanged?.call(v);
          },
        ),
      ),
    );
  }
}

/// Anything pressable: it dips a little under the finger so the tap is felt.
class Tap extends StatefulWidget {
  const Tap({super.key, required this.onTap, required this.child});
  final VoidCallback? onTap;
  final Widget child;

  @override
  State<Tap> createState() => _TapState();
}

class _TapState extends State<Tap> {
  bool _down = false;

  void _set(bool down) => setState(() => _down = down);

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: widget.onTap,
      onTapDown: widget.onTap == null ? null : (_) => _set(true),
      onTapUp: widget.onTap == null ? null : (_) => _set(false),
      onTapCancel: widget.onTap == null ? null : () => _set(false),
      child: AnimatedScale(
        scale: _down ? 0.97 : 1,
        duration: const Duration(milliseconds: 110),
        curve: Curves.easeOut,
        child: widget.child,
      ),
    );
  }
}

/// A plain text page: About, privacy, help.
class InfoScreen extends StatelessWidget {
  const InfoScreen({super.key, required this.title, required this.lines, this.action});
  final String title;
  final List<String> lines;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: title,
      children: [
        CardBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final (i, l) in lines.indexed) ...[
                if (i > 0) const SizedBox(height: 12),
                Text(l, style: body(14)),
              ],
            ],
          ),
        ),
        ?action,
      ],
    );
  }
}

Future<bool> confirm(BuildContext context, String title, String text, String action) async {
  final ok = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      title: Text(title, style: head(18)),
      content: Text(text, style: body(14, color: C.inkSoft)),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context, false),
          child: Text(tr.cancel, style: body(14, weight: FontWeight.w600, color: C.muted)),
        ),
        TextButton(
          onPressed: () => Navigator.pop(context, true),
          child: Text(action, style: body(14, weight: FontWeight.w700, color: C.redAction)),
        ),
      ],
    ),
  );
  return ok ?? false;
}

/// Flutter runs animations at 5 % speed when the device asks for reduced motion, which turns page
/// changes into a jump. Routes and the main app animations keep their full length here.
AnimationController steadyController(Duration duration, TickerProvider vsync) =>
    AnimationController(duration: duration, vsync: vsync, animationBehavior: AnimationBehavior.preserve);

mixin _SteadyRoute<T> on TransitionRoute<T> {
  @override
  AnimationController createAnimationController() => AnimationController(
    duration: transitionDuration,
    reverseDuration: reverseTransitionDuration,
    vsync: navigator!,
    animationBehavior: AnimationBehavior.preserve,
  );
}

class SmoothRoute<T> extends MaterialPageRoute<T> with _SteadyRoute<T> {
  SmoothRoute(Widget page) : super(builder: (_) => page);
}

/// Fades in, with an optional small rise.
class SoftRoute<T> extends PageRouteBuilder<T> with _SteadyRoute<T> {
  SoftRoute(Widget page, {int ms = 450, bool rise = false})
    : super(
        transitionDuration: Duration(milliseconds: ms),
        pageBuilder: (_, _, _) => page,
        transitionsBuilder: (_, a, _, child) {
          final c = CurvedAnimation(parent: a, curve: const Cubic(.2, .8, .3, 1));
          return FadeTransition(
            opacity: c,
            child: rise
                ? SlideTransition(
                    position: Tween(begin: const Offset(0, 0.03), end: Offset.zero).animate(c),
                    child: child,
                  )
                : child,
          );
        },
      );
}

void go(BuildContext context, Widget page) => Navigator.push(context, SmoothRoute<void>(page));

/// Between whole parts of the app (log in, loading, log out): a soft fade, and no way back.
void fadeTo(BuildContext context, Widget page) {
  Navigator.of(context, rootNavigator: true).pushAndRemoveUntil(SoftRoute<void>(page), (_) => false);
}

void toast(BuildContext context, String text) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(text), behavior: SnackBarBehavior.floating));
}

/// The text size chosen in Settings, on top of the phone's own text size, so Largest is always larger than what the
/// phone already shows (docs/app-issues.md U42).
class TextSizeScope extends StatelessWidget {
  const TextSizeScope({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: demo,
      builder: (context, _) {
        final media = MediaQuery.of(context);
        final phone = media.textScaler.scale(100) / 100;
        return MediaQuery(data: media.copyWith(textScaler: TextScaler.linear(phone * demo.textScale)), child: child);
      },
    );
  }
}

/// "about " before an estimate's number: small and grey, so the number stands out (owner, 30 Nov 2026: too large).
List<InlineSpan> aboutSpans(Metric m) =>
    m.approx ? [TextSpan(text: tr.aboutWord, style: body(13, weight: FontWeight.w600, color: C.muted))] : const [];

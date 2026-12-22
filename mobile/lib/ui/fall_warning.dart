import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../src/push.dart';
import 'language.dart';
import 'tokens.dart';
import 'widgets.dart';

/// The phone side is in android/.../MainActivity.kt.
const alertChannel = MethodChannel('gaitsafe/alert');

/// The phone's notification sound and a vibration; a phone on silent stays silent.
Future<void> playAlert() async {
  try {
    await alertChannel.invokeMethod<void>('play');
  } on MissingPluginException {
    // web: the window alone
  } on PlatformException catch (e) {
    debugPrint('alert sound failed: ${e.message}');
  }
}

/// A possible fall that arrived while the app is open (docs/app-issues.md U89): Android shows no notification then.
/// It follows [message], so a second fall replaces the words instead of opening a second window.
class FallWarning extends StatelessWidget {
  const FallWarning({super.key, required this.message, required this.onOpen});
  final ValueListenable<PushMessage?> message;
  final Future<void> Function() onOpen;

  @override
  Widget build(BuildContext context) {
    return Dialog(
      backgroundColor: C.redTint,
      surfaceTintColor: Colors.transparent,
      insetPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 24),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 24, 20, 12),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const IconBox(Icons.person_rounded, bg: C.red, color: Color(0xFF5A1410), size: 64, round: true),
            const SizedBox(height: 14),
            Text(tr.possibleFall, textAlign: TextAlign.center, style: head(24, color: C.redInk)),
            const SizedBox(height: 6),
            ValueListenableBuilder(
              valueListenable: message,
              builder: (context, m, _) =>
                  Text(m?.text ?? '', textAlign: TextAlign.center, style: body(15, color: C.redSoft)),
            ),
            const SizedBox(height: 20),
            SoftButton(tr.openAlert, onTap: onOpen),
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: Text(tr.close, style: body(14, weight: FontWeight.w600, color: C.redInk)),
            ),
          ],
        ),
      ),
    );
  }
}

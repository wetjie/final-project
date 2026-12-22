import 'package:flutter/material.dart';

import '../src/api/api_client.dart';
import '../src/api/models.dart' as api;
import 'live.dart';
import 'loading_screen.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'widgets.dart';
import 'language.dart';

void _enter(BuildContext context) => fadeTo(context, const LoadingScreen());

String _email = '';
String _password = '';
String _signUpName = '';

/// What is wrong with Create account step 1, or null (docs/app-issues.md U39: it went on with every field empty).
String? signUpProblem(String name, String email, String password, {String phone = ''}) {
  if (name.trim().isEmpty) return tr.enterYourName;
  if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email.trim())) return tr.enterAValidEmailAddress;
  if (phoneProblem(phone) case final p?) return p;
  if (password.length < 8) return tr.useAtLeast8CharactersFor;
  return null;
}

/// The phone number is optional; given, it has 7 to 15 digits (ITU-T E.164: at most 15) with an optional leading +
/// and spaces, dashes or brackets. The server checks the same (backend/app/validation.py PHONE_RE; app-issues U65).
String? phoneProblem(String phone) {
  final p = phone.trim();
  if (p.isEmpty || RegExp(r'^\+?(?:[ ()-]*\d){7,15}[ ()-]*$').hasMatch(p)) return null;
  return tr.enterAPhoneNumberWith7;
}

/// Runs a server call; a failure becomes a message on the page.
Future<bool> serverCall(BuildContext context, Future<void> Function() call) async {
  try {
    await call();
    return true;
  } on ApiException catch (e) {
    if (context.mounted) toast(context, e.describe()); // which field is wrong and why, not just "Invalid input." (U39)
    return false;
  }
}

const relations = ['Son or daughter', 'Spouse', 'Caregiver', 'Other'];

class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: PageBg(
        child: SafeArea(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(24, 40, 24, 32),
            children: [
              Center(
                child: Container(
                  width: 104,
                  height: 104,
                  clipBehavior: Clip.antiAlias,
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(28),
                    boxShadow: const [BoxShadow(color: Color(0x1F4A3AA0), blurRadius: 24, offset: Offset(0, 8))],
                  ),
                  child: Image.asset('assets/images/logo_full.png', semanticLabel: tr.gaitsafeAiLogo),
                ),
              ),
              const SizedBox(height: 12),
              Center(
                child: Text.rich(
                  TextSpan(
                    text: 'GaitSafe ',
                    style: head(28, color: C.violet),
                    children: [TextSpan(text: 'AI', style: head(28, color: C.teal))],
                  ),
                ),
              ),
              const SizedBox(height: 8),
              Text(
                tr.knowHowYourLovedOneIs,
                textAlign: TextAlign.center,
                style: body(15, color: C.violetSoft),
              ),
              const SizedBox(height: 26),
              Field(
                label: tr.email,
                icon: Icons.mail_outline_rounded,
                hint: 'name@example.com',
                keyboard: TextInputType.emailAddress,
                onChanged: (v) => _email = v.trim(),
              ),
              const SizedBox(height: 16),
              Field(
                label: tr.password,
                icon: Icons.lock_outline_rounded,
                hint: tr.yourPassword,
                password: true,
                onChanged: (v) => _password = v,
              ),
              const SizedBox(height: 16),
              SoftButton(
                tr.logIn,
                onTap: () async {
                  final l = live;
                  if (l != null) {
                    final ok = await serverCall(context, () async {
                      await l.session.signIn(_email, _password);
                      await l.open();
                    });
                    if (!ok) return;
                  }
                  if (context.mounted) _enter(context);
                },
              ),
              const SizedBox(height: 10),
              Center(
                child: TextButton(
                  // a code by email (docs/app-issues.md U86; before, U45 only said whom to ask)
                  onPressed: () => go(context, const ForgotPasswordScreen()),
                  child: Text(tr.forgotPassword, style: body(14, weight: FontWeight.w600, color: C.violetLink)),
                ),
              ),
              const SizedBox(height: 16),
              _SwitchLine(tr.newHere, tr.createAnAccount, () => go(context, const RegisterScreen())),
            ],
          ),
        ),
      ),
    );
  }
}

/// A reset problem as a plain sentence: a wrong or expired code, no email service, or the usual network text.
String resetProblem(ApiException e) {
  if (e.code == 'email_unavailable') return tr.resetEmailUnavailable;
  if (e.status == 400) return tr.resetCodeWrong;
  return e.describe();
}

/// Forgot password (docs/app-issues.md U86): the server emails a 6-digit code, then the code and a new password set
/// it. The page never says whether the email has an account, because the server does not tell.
class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  String _email = '';
  String _code = '';
  String _new = '';
  String _again = '';
  String? _sentTo;

  Future<bool> _call(Future<void> Function() call) async {
    try {
      await call();
      return true;
    } on ApiException catch (e) {
      if (mounted) toast(context, resetProblem(e));
      return false;
    }
  }

  Future<void> _sendCode(String email) async {
    final l = live;
    if (l == null) return toast(context, tr.resetNeedsServer);
    if (!await _call(() => l.session.api.requestPasswordReset(email))) return;
    if (mounted) setState(() => _sentTo = email);
  }

  Future<void> _setPassword(String email) async {
    if (!RegExp(r'^\d{6}$').hasMatch(_code.trim())) return toast(context, tr.enterTheCodeFromEmail);
    if (_new.length < 8) return toast(context, tr.useAtLeast8Characters);
    if (_new != _again) return toast(context, tr.theTwoNewPasswordsDoNot);
    final l = live;
    if (l == null) return toast(context, tr.resetNeedsServer);
    if (!await _call(() => l.session.api.confirmPasswordReset(email, _code.trim(), _new))) return;
    if (!mounted) return;
    toast(context, tr.passwordChangedSignIn);
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final sentTo = _sentTo;
    return SubPage(
      title: tr.resetPassword,
      children: sentTo == null
          ? [
              Text(tr.resetPasswordIntro, style: body(14, color: C.violetSoft)),
              Field(
                label: tr.email,
                icon: Icons.mail_outline_rounded,
                hint: 'name@example.com',
                keyboard: TextInputType.emailAddress,
                onChanged: (v) => _email = v,
              ),
              SoftButton(tr.emailMeACode, onTap: () async {
                final email = _email.trim().toLowerCase();
                if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email)) {
                  return toast(context, tr.enterAValidEmailAddress);
                }
                await _sendCode(email);
              }),
            ]
          : [
              Text(tr.resetCodeSent(sentTo), style: body(14, color: C.violetSoft)),
              Field(
                key: const ValueKey('reset-code'), // its own field: without a key it keeps the email typed in step 1 (U88)
                label: tr.resetCode,
                icon: Icons.pin_outlined,
                hint: tr.sixDigitCode,
                keyboard: TextInputType.number,
                onChanged: (v) => _code = v,
              ),
              Field(
                label: tr.newPassword,
                icon: Icons.lock_outline_rounded,
                hint: tr.atLeast8Characters,
                password: true,
                onChanged: (v) => _new = v,
              ),
              Field(
                label: tr.newPasswordAgain,
                icon: Icons.lock_outline_rounded,
                hint: tr.typeItAgain,
                password: true,
                onChanged: (v) => _again = v,
              ),
              SoftButton(tr.setNewPassword, onTap: () => _setPassword(sentTo)),
              Center(
                child: TextButton(
                  onPressed: () => _sendCode(sentTo),
                  child: Text(tr.sendANewCode, style: body(14, weight: FontWeight.w600, color: C.violetLink)),
                ),
              ),
            ],
    );
  }
}

class _SwitchLine extends StatelessWidget {
  const _SwitchLine(this.text, this.action, this.onTap);
  final String text;
  final String action;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Text(text, style: body(14, color: C.violetSoft)),
        Tap(
          onTap: onTap,
          child: Text(action, style: body(14, weight: FontWeight.w700, color: C.violetLink)),
        ),
      ],
    );
  }
}

class _Steps extends StatelessWidget {
  const _Steps(this.step);
  final int step;

  @override
  Widget build(BuildContext context) {
    Widget bar(bool on) => Expanded(
      child: Container(
        height: 5,
        decoration: BoxDecoration(
          color: on ? const Color(0xFF8E7BE6) : C.fieldLine,
          borderRadius: BorderRadius.circular(3),
        ),
      ),
    );
    return Column(
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const BackBtn(),
            Text(tr.stepOf2(step), style: body(13, weight: FontWeight.w600, color: C.violetSoft)),
          ],
        ),
        const SizedBox(height: 18),
        Row(children: [bar(true), const SizedBox(width: 6), bar(step == 2)]),
      ],
    );
  }
}

class _Title extends StatelessWidget {
  const _Title(this.title, this.text);
  final String title;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: head(26, color: C.violet)),
        const SizedBox(height: 4),
        Text(text, style: body(14, color: C.violetSoft)),
      ],
    );
  }
}

class RegisterScreen extends StatelessWidget {
  const RegisterScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: AppPage(
        children: [
          const _Steps(1),
          _Title(tr.aboutYou, tr.youWillGetTheAlerts),
          Field(
            label: tr.yourName,
            icon: Icons.person_outline_rounded,
            hint: tr.fullName,
            onChanged: (v) {
              demo.userName = v;
              _signUpName = v;
            },
          ),
          Field(
            label: tr.email,
            icon: Icons.mail_outline_rounded,
            hint: 'name@example.com',
            keyboard: TextInputType.emailAddress,
            onChanged: (v) {
              demo.email = v;
              _email = v.trim();
            },
          ),
          Field(
            label: tr.phoneOptional,
            icon: Icons.phone_outlined,
            hint: '+60 12-345 6789',
            keyboard: TextInputType.phone,
            onChanged: (v) => demo.phone = v,
          ),
          DropField(
            label: tr.youAreHisOrHer,
            icon: Icons.favorite_border_rounded,
            hint: tr.chooseOne,
            options: relations, show: relationText,
            onChanged: (v) => demo.relation = v,
          ),
          Field(
            label: tr.password,
            icon: Icons.lock_outline_rounded,
            hint: tr.atLeast8Characters,
            password: true,
            onChanged: (v) => _password = v,
          ),
          SoftButton(tr.next, onTap: () {
            final problem = signUpProblem(_signUpName, _email, _password, phone: demo.phone);
            if (problem != null) return toast(context, problem);
            go(context, const RegisterElderScreen());
          }),
          _SwitchLine(tr.alreadyHaveAnAccount, tr.logIn, () => Navigator.pop(context)),
        ],
      ),
    );
  }
}

/// A person is added at sign-up only when a name is given; otherwise the account is made without one (U50).
bool addsPerson(String name) => name.trim().isNotEmpty;

/// Sign-up creates the account unless this same account is already signed in (a retry after the person could not
/// be added). Owner, 7 Dec 2026: an account still signed in on the phone was entered instead of the new one.
bool createsAccount(api.FamilyMember? member, String email) =>
    member == null || (member.email ?? '').trim().toLowerCase() != email.trim().toLowerCase();

class RegisterElderScreen extends StatelessWidget {
  const RegisterElderScreen({super.key});

  Future<void> _create(BuildContext context, {required bool withElder}) async {
    final l = live;
    if (l != null) {
      final ok = await serverCall(context, () async {
        if (createsAccount(l.session.member, _email)) {
          await l.session.register(
            email: _email,
            password: _password,
            fullName: demo.userName,
            phone: demo.phone,
            relationship: demo.relation,
          );
        }
        if (withElder && addsPerson(demo.elderName)) await l.createElder();
        await l.load();
      });
      if (!ok) return;
    }
    if (context.mounted) _enter(context);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: AppPage(
        children: [
          const _Steps(2),
          _Title(tr.whoYouLookAfter, tr.thePersonTheCameraWillWatch),
          Field(
            label: tr.name,
            icon: Icons.person_outline_rounded,
            hint: tr.eGPapa,
            onChanged: (v) => demo.elderName = v,
          ),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Field(
                  label: tr.ageOptional,
                  icon: Icons.cake_outlined,
                  hint: tr.eG72,
                  keyboard: TextInputType.number,
                  onChanged: (v) => demo.elderAge = v,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: DropField(
                  label: tr.genderOptional,
                  icon: Icons.wc_rounded,
                  hint: tr.choose,
                  options: const ['Male', 'Female'], show: genderText,
                  onChanged: (v) => demo.elderGender = v,
                ),
              ),
            ],
          ),
          Field(
            label: tr.heightCmOptional,
            icon: Icons.height_rounded,
            hint: tr.eG165,
            keyboard: TextInputType.number,
            onChanged: (v) => demo.elderHeight = v,
          ),
          Text(tr.heightLetsTheAppEstimateWalking, style: body(12, color: C.violetSoft)),
          SoftButton(tr.createAccount, onTap: () => _create(context, withElder: true)),
          const SizedBox(height: 10),
          Tap(
            onTap: () => _create(context, withElder: false),
            child: Container(
              height: 52,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(26),
                border: Border.all(color: C.violetLink.withValues(alpha: 0.4)),
              ),
              child: Text(tr.skipForNow, style: body(15, weight: FontWeight.w600, color: C.violetLink)),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Center(
              child: Text(tr.youCanAddThePersonLater, style: body(12, color: C.violetSoft)),
            ),
          ),
        ],
      ),
    );
  }
}

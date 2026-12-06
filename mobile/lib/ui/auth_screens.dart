import 'package:flutter/material.dart';

import '../src/api/api_client.dart';
import '../src/api/models.dart' as api;
import 'live.dart';
import 'loading_screen.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'widgets.dart';

void _enter(BuildContext context) => fadeTo(context, const LoadingScreen());

String _email = '';
String _password = '';
String _signUpName = '';

/// What is wrong with Create account step 1, or null (docs/app-issues.md U39: it went on with every field empty).
String? signUpProblem(String name, String email, String password, {String phone = ''}) {
  if (name.trim().isEmpty) return 'Enter your name.';
  if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email.trim())) return 'Enter a valid email address.';
  if (phoneProblem(phone) case final p?) return p;
  if (password.length < 8) return 'Use at least 8 characters for the password.';
  return null;
}

/// The phone number is optional; given, it has 7 to 15 digits (ITU-T E.164: at most 15) with an optional leading +
/// and spaces, dashes or brackets. The server checks the same (backend/app/validation.py PHONE_RE; app-issues U65).
String? phoneProblem(String phone) {
  final p = phone.trim();
  if (p.isEmpty || RegExp(r'^\+?(?:[ ()-]*\d){7,15}[ ()-]*$').hasMatch(p)) return null;
  return 'Enter a phone number with 7 to 15 digits, or leave it empty.';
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
                  child: Image.asset('assets/images/logo_full.png', semanticLabel: 'GaitSafe AI logo'),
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
                'Know how your loved one is walking, every day.',
                textAlign: TextAlign.center,
                style: body(15, color: C.violetSoft),
              ),
              const SizedBox(height: 26),
              Field(
                label: 'Email',
                icon: Icons.mail_outline_rounded,
                hint: 'name@example.com',
                keyboard: TextInputType.emailAddress,
                onChanged: (v) => _email = v.trim(),
              ),
              const SizedBox(height: 16),
              Field(
                label: 'Password',
                icon: Icons.lock_outline_rounded,
                hint: 'Your password',
                password: true,
                onChanged: (v) => _password = v,
              ),
              const SizedBox(height: 16),
              SoftButton(
                'Log in',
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
                  // no reset by email in this version (docs/app-issues.md U45): say so and whom to ask
                  onPressed: () => showDialog<void>(
                    context: context,
                    builder: (context) => AlertDialog(
                      backgroundColor: Colors.white,
                      surfaceTintColor: Colors.transparent,
                      title: Text('Forgot password?', style: head(18)),
                      content: Text(
                        'Resetting a password by email is not available yet. Ask the GaitSafe AI team to reset it '
                        'for you. If you are still signed in on another phone, you can change it in Settings.',
                        style: body(14, color: C.inkSoft),
                      ),
                      actions: [
                        TextButton(onPressed: () => Navigator.pop(context), child: Text('OK', style: body(14, weight: FontWeight.w700, color: C.violet))),
                      ],
                    ),
                  ),
                  child: Text('Forgot password?', style: body(14, weight: FontWeight.w600, color: C.violetLink)),
                ),
              ),
              const SizedBox(height: 16),
              _SwitchLine('New here? ', 'Create an account', () => go(context, const RegisterScreen())),
            ],
          ),
        ),
      ),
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
            Text('Step $step of 2', style: body(13, weight: FontWeight.w600, color: C.violetSoft)),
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
          const _Title('About you', 'You will get the alerts.'),
          Field(
            label: 'Your name',
            icon: Icons.person_outline_rounded,
            hint: 'Full name',
            onChanged: (v) {
              demo.userName = v;
              _signUpName = v;
            },
          ),
          Field(
            label: 'Email',
            icon: Icons.mail_outline_rounded,
            hint: 'name@example.com',
            keyboard: TextInputType.emailAddress,
            onChanged: (v) {
              demo.email = v;
              _email = v.trim();
            },
          ),
          Field(
            label: 'Phone (optional)',
            icon: Icons.phone_outlined,
            hint: '+60 12-345 6789',
            keyboard: TextInputType.phone,
            onChanged: (v) => demo.phone = v,
          ),
          DropField(
            label: 'You are his or her',
            icon: Icons.favorite_border_rounded,
            hint: 'Choose one',
            options: relations,
            onChanged: (v) => demo.relation = v,
          ),
          Field(
            label: 'Password',
            icon: Icons.lock_outline_rounded,
            hint: 'At least 8 characters',
            password: true,
            onChanged: (v) => _password = v,
          ),
          SoftButton('Next', onTap: () {
            final problem = signUpProblem(_signUpName, _email, _password, phone: demo.phone);
            if (problem != null) return toast(context, problem);
            go(context, const RegisterElderScreen());
          }),
          _SwitchLine('Already have an account? ', 'Log in', () => Navigator.pop(context)),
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
          const _Title('Who you look after', 'The person the camera will watch.'),
          Field(
            label: 'Name',
            icon: Icons.person_outline_rounded,
            hint: 'e.g. Papa',
            onChanged: (v) => demo.elderName = v,
          ),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Field(
                  label: 'Age (optional)',
                  icon: Icons.cake_outlined,
                  hint: 'e.g. 72',
                  keyboard: TextInputType.number,
                  onChanged: (v) => demo.elderAge = v,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: DropField(
                  label: 'Gender (optional)',
                  icon: Icons.wc_rounded,
                  hint: 'Choose',
                  options: const ['Male', 'Female'],
                  onChanged: (v) => demo.elderGender = v,
                ),
              ),
            ],
          ),
          Field(
            label: 'Height (cm, optional)',
            icon: Icons.height_rounded,
            hint: 'e.g. 165',
            keyboard: TextInputType.number,
            onChanged: (v) => demo.elderHeight = v,
          ),
          Text('Height lets the app estimate walking speed and stride length.', style: body(12, color: C.violetSoft)),
          SoftButton('Create account', onTap: () => _create(context, withElder: true)),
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
              child: Text('Skip for now', style: body(15, weight: FontWeight.w600, color: C.violetLink)),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Center(
              child: Text('You can add the person later in Profile.', style: body(12, color: C.violetSoft)),
            ),
          ),
        ],
      ),
    );
  }
}

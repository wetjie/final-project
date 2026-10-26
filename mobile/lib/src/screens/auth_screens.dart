import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';

final _email = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

String? _required(String? v, String what) => (v == null || v.trim().isEmpty) ? 'Enter $what.' : null;

/// The prototype's auth layout: one white card on a lavender page.
class _AuthCard extends StatelessWidget {
  const _AuthCard({required this.children, this.back = false});
  final List<Widget> children;
  final bool back;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Scaffold(
      backgroundColor: c.card,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
            child: Container(
              constraints: const BoxConstraints(maxWidth: 400),
              padding: const EdgeInsets.fromLTRB(24, 20, 24, 28),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (back)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: IconButton(
                        tooltip: 'Back',
                        icon: Icon(Icons.arrow_back, color: c.primary),
                        onPressed: () => Navigator.of(context).maybePop(),
                      ),
                    )
                  else
                    const SizedBox(height: 8),
                  ...children,
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Logo extends StatelessWidget {
  const _Logo({required this.subtitle});
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Column(
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(30),
          child: Image.asset('assets/images/logo.png', width: 72, height: 72, semanticLabel: 'GaitSafe AI logo'),
        ),
        const SizedBox(height: 12),
        Semantics(
          header: true,
          child: Text(
            'GaitSafe AI',
            style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: c.primary, letterSpacing: -0.6),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          subtitle,
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: c.device, letterSpacing: 0.35),
        ),
      ],
    );
  }
}

/// Label above the field, as in the prototype.
class _Field extends StatelessWidget {
  const _Field({required this.label, required this.child});
  final String label;
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: context.colors.inkSoft),
        ),
        const SizedBox(height: 6),
        child,
      ],
    ),
  );
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 16),
    child: Note(text, icon: Icons.error_outline, tone: context.colors.urgent),
  );
}

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _form = GlobalKey<FormState>();
  final _emailCtl = TextEditingController();
  final _passwordCtl = TextEditingController();
  bool _obscure = true;
  bool _busy = false;
  String? _error;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await SessionScope.read(context).signIn(_emailCtl.text.trim(), _passwordCtl.text);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return _AuthCard(
      children: [
        const _Logo(subtitle: 'AIOT-BASED VISION GAIT ANALYSIS SYSTEM'),
        const SizedBox(height: 12),
        Form(
          key: _form,
          child: AutofillGroup(
            child: Column(
              children: [
                _Field(
                  label: 'Email',
                  child: TextFormField(
                    controller: _emailCtl,
                    decoration: const InputDecoration(
                      hintText: 'name@example.com',
                      prefixIcon: Icon(Icons.email_outlined, size: 20),
                    ),
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    textInputAction: TextInputAction.next,
                    validator: (v) => _required(v, 'your email'),
                  ),
                ),
                _Field(
                  label: 'Password',
                  child: TextFormField(
                    controller: _passwordCtl,
                    obscureText: _obscure,
                    decoration: InputDecoration(
                      hintText: 'Enter your password',
                      prefixIcon: const Icon(Icons.lock_outline, size: 20),
                      suffixIcon: IconButton(
                        tooltip: _obscure ? 'Show password' : 'Hide password',
                        icon: Icon(_obscure ? Icons.visibility_off_outlined : Icons.visibility_outlined, size: 20),
                        onPressed: () => setState(() => _obscure = !_obscure),
                      ),
                    ),
                    autofillHints: const [AutofillHints.password],
                    onFieldSubmitted: (_) => _submit(),
                    validator: (v) => (v == null || v.isEmpty) ? 'Enter your password.' : null,
                  ),
                ),
              ],
            ),
          ),
        ),
        if (_error != null) _ErrorBox(_error!),
        const SizedBox(height: 28),
        FilledButton(
          onPressed: _busy ? null : _submit,
          child: _busy
              ? const SizedBox(
                  width: 22,
                  height: 22,
                  child: CircularProgressIndicator(strokeWidth: 2.5, color: Colors.white),
                )
              : const Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [Text('Log in'), SizedBox(width: 8), Icon(Icons.arrow_forward_rounded, size: 20)],
                ),
        ),
        const SizedBox(height: 22),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text("Don't have an account?", style: TextStyle(fontSize: 14, color: c.inkSoft)),
            TextButton(
              onPressed: _busy
                  ? null
                  : () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const RegisterScreen())),
              child: const Text('Register'),
            ),
          ],
        ),
        const SizedBox(height: 4),
        Text(notADiagnosis, textAlign: TextAlign.center, style: context.text.bodySmall),
      ],
    );
  }
}

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _emailCtl = TextEditingController();
  final _password = TextEditingController();
  final _phone = TextEditingController();
  final _relationship = TextEditingController();
  bool _busy = false;
  String? _error;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await SessionScope.read(context).register(
        email: _emailCtl.text.trim(),
        password: _password.text,
        fullName: _name.text.trim(),
        phone: _phone.text.trim(),
        relationship: _relationship.text.trim(),
      );
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.describe());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return _AuthCard(
      back: true,
      children: [
        const _Logo(subtitle: 'Create a family account'),
        Form(
          key: _form,
          child: Column(
            children: [
              _Field(
                label: 'Your name',
                child: TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(
                    hintText: 'John Tan',
                    prefixIcon: Icon(Icons.person_outline, size: 20),
                  ),
                  autofillHints: const [AutofillHints.name],
                  validator: (v) => _required(v, 'your name'),
                ),
              ),
              _Field(
                label: 'Email',
                child: TextFormField(
                  controller: _emailCtl,
                  decoration: const InputDecoration(
                    hintText: 'name@example.com',
                    prefixIcon: Icon(Icons.email_outlined, size: 20),
                  ),
                  keyboardType: TextInputType.emailAddress,
                  autofillHints: const [AutofillHints.email],
                  validator: (v) =>
                      _required(v, 'your email') ?? (_email.hasMatch(v!.trim()) ? null : 'Enter a valid email.'),
                ),
              ),
              _Field(
                label: 'Password',
                child: TextFormField(
                  controller: _password,
                  decoration: const InputDecoration(
                    hintText: 'At least 8 characters',
                    prefixIcon: Icon(Icons.lock_outline, size: 20),
                  ),
                  obscureText: true,
                  autofillHints: const [AutofillHints.newPassword],
                  validator: (v) => (v == null || v.length < 8) ? 'Use at least 8 characters.' : null,
                ),
              ),
              _Field(
                label: 'Phone (optional)',
                child: TextFormField(
                  controller: _phone,
                  decoration: const InputDecoration(
                    hintText: '+60 12-345 6789',
                    prefixIcon: Icon(Icons.phone_outlined, size: 20),
                  ),
                  keyboardType: TextInputType.phone,
                  autofillHints: const [AutofillHints.telephoneNumber],
                ),
              ),
              _Field(
                label: 'Relationship (optional)',
                child: TextFormField(
                  controller: _relationship,
                  decoration: const InputDecoration(
                    hintText: 'Son, daughter…',
                    prefixIcon: Icon(Icons.family_restroom_outlined, size: 20),
                  ),
                ),
              ),
            ],
          ),
        ),
        if (_error != null) _ErrorBox(_error!),
        const SizedBox(height: 28),
        FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Creating…' : 'Create account')),
      ],
    );
  }
}

/// Adds the person being monitored. Shown on first sign-in and from Settings.
class AddElderlyScreen extends StatefulWidget {
  const AddElderlyScreen({super.key, this.firstRun = false});
  final bool firstRun;

  @override
  State<AddElderlyScreen> createState() => _AddElderlyScreenState();
}

class _AddElderlyScreenState extends State<AddElderlyScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _age = TextEditingController();
  final _height = TextEditingController();
  String? _gender;
  bool _busy = false;
  String? _error;

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final session = SessionScope.read(context);
    try {
      final e = await session.api.createElderly(
        fullName: _name.text.trim(),
        age: int.tryParse(_age.text.trim()),
        gender: _gender,
        heightCm: int.tryParse(_height.text.trim()),
      );
      await session.reloadElderly();
      session.select(e.id);
      if (mounted && !widget.firstRun) Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.describe());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String? _range(String? v, int lo, int hi, String what) {
    if (v == null || v.trim().isEmpty) return null;
    final n = int.tryParse(v.trim());
    return (n == null || n < lo || n > hi) ? '$what must be a whole number from $lo to $hi.' : null;
  }

  @override
  Widget build(BuildContext context) {
    return _AuthCard(
      back: !widget.firstRun,
      children: [
        const _Logo(subtitle: 'Who are you looking after?'),
        if (widget.firstRun) ...[
          const SizedBox(height: 12),
          Text(
            'Add the person whose walking the camera will watch. You can share them with other family members later.',
            textAlign: TextAlign.center,
            style: context.text.bodyMedium,
          ),
        ],
        Form(
          key: _form,
          child: Column(
            children: [
              _Field(
                label: 'Name',
                child: TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(hintText: 'Ah Hock Tan', prefixIcon: Icon(Icons.elderly, size: 20)),
                  validator: (v) => _required(v, 'a name'),
                ),
              ),
              _Field(
                label: 'Age (optional)',
                child: TextFormField(
                  controller: _age,
                  decoration: const InputDecoration(
                    hintText: '72',
                    helperText: 'The gait model compares walks with adults of a similar age.',
                  ),
                  keyboardType: TextInputType.number,
                  validator: (v) => _range(v, 0, 130, 'Age'),
                ),
              ),
              _Field(
                label: 'Gender (optional)',
                child: DropdownButtonFormField<String>(
                  initialValue: _gender,
                  hint: const Text('Choose'),
                  items: [for (final g in genderLabels.entries) DropdownMenuItem(value: g.key, child: Text(g.value))],
                  onChanged: (v) => setState(() => _gender = v),
                ),
              ),
              _Field(
                label: 'Height in cm (optional)',
                child: TextFormField(
                  controller: _height,
                  decoration: const InputDecoration(
                    hintText: '165',
                    helperText: 'Lets the app estimate distances such as stride length. They stay estimates.',
                  ),
                  keyboardType: TextInputType.number,
                  validator: (v) => _range(v, 100, 220, 'Height'),
                ),
              ),
            ],
          ),
        ),
        if (_error != null) _ErrorBox(_error!),
        const SizedBox(height: 28),
        FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Adding…' : 'Add person')),
        if (widget.firstRun) ...[
          const SizedBox(height: 8),
          TextButton(onPressed: () => SessionScope.read(context).signOut(), child: const Text('Log out')),
        ],
      ],
    );
  }
}

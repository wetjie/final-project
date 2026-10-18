import 'package:flutter/material.dart';

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  // Account & Family Member Controllers
  final TextEditingController _usernameController = TextEditingController();
  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _phoneController = TextEditingController();
  final TextEditingController _passwordController = TextEditingController();
  final TextEditingController _confirmPasswordController = TextEditingController();

  // Elderly User Controllers
  final TextEditingController _elderNameController = TextEditingController();
  final TextEditingController _elderAgeController = TextEditingController();
  String _selectedGender = "Male";
  String? _selectedRelationship;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFDFE2F6),
      appBar: AppBar(
        backgroundColor: const Color(0xFFF4F5FF),
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back, color: Color(0xFF003C90)),
          onPressed: () => Navigator.pop(context),
        ),
        titleSpacing: 0,
        title: const Text(
          'GaitSafe AI',
          style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Color(0xFF003C90), letterSpacing: -0.6),
        ),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 20.0),
          child: Column(
            children: [
              const SizedBox(height: 10),
              Builder(
                builder: (context) {
                  return ShaderMask(
                    shaderCallback: (Rect bounds) {
                      return const LinearGradient(
                        colors: [Color(0xFF4071B6), Color(0xFF31578B), Color(0xFF1C3150)],
                        stops: [0.0, 0.4128, 0.9984],
                      ).createShader(bounds);
                    },
                    child: const Text(
                      'Registration Account',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 32,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                        letterSpacing: -0.68,
                      ),
                    ),
                  );
                },
              ),
              const SizedBox(height: 8),
              const SizedBox(
                width: 347,
                child: Text(
                  "Create an account to begin monitoring your loved one's mobility and health trends.",
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w400, color: Color(0xFF434653), height: 1.4),
                ),
              ),
              const SizedBox(height: 20),
              Container(
                width: 364,
                padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 28.0),
                decoration: BoxDecoration(
                  color: Colors.white,
                  border: Border.all(color: const Color(0xFFD3D3D3)),
                  borderRadius: BorderRadius.circular(20),
                  boxShadow: [
                    BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 16, offset: const Offset(0, 4)),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // 1. 家属 (Family Member) 账号信息
                    _buildInputLabel("User Name"),
                    _buildTextField(controller: _usernameController, hint: "Enter your user name", icon: Icons.person_outline),
                    const SizedBox(height: 16),
                    _buildInputLabel("Email Address"),
                    _buildTextField(controller: _emailController, hint: "name@example.com", icon: Icons.email_outlined),
                    const SizedBox(height: 16),
                    _buildInputLabel("Phone Number"),
                    _buildTextField(controller: _phoneController, hint: "+6012-345 678", icon: Icons.phone_outlined),
                    const SizedBox(height: 20),

                    // 🌟 ---- ELDER ---- 分割线
                    Row(
                      children: [
                        Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.4))),
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 12.0),
                          child: Text("ELDER", style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF003C90), letterSpacing: 1.5)),
                        ),
                        Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.4))),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // 2. 被照顾老人 (ElderlyUser) 信息
                    _buildInputLabel("Elderly Full Name"),
                    _buildTextField(controller: _elderNameController, hint: "Enter elderly full name", icon: Icons.elderly_outlined),
                    const SizedBox(height: 16),

                    Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              _buildInputLabel("Age"),
                              _buildTextField(controller: _elderAgeController, hint: "e.g. 72", icon: Icons.cake_outlined, isNumber: true),
                            ],
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              _buildInputLabel("Gender"),
                              SizedBox(
                                height: 50,
                                child: DropdownButtonFormField<String>(
                                  initialValue: _selectedGender,
                                  isExpanded: true,
                                  icon: const Icon(Icons.keyboard_arrow_down, color: Color(0xFF6B7280)),
                                  dropdownColor: Colors.white,
                                  menuMaxHeight: 200,
                                  style: const TextStyle(fontSize: 15, color: Color(0xFF121C2A), fontFamily: 'Inter'),
                                  decoration: InputDecoration(
                                    filled: true,
                                    fillColor: const Color(0xFFF8F9FF),
                                    contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 12),
                                    enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFFC3C6D5))),
                                    focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                                  ),
                                  items: const [
                                    DropdownMenuItem(value: "Male", child: Text("Male")),
                                    DropdownMenuItem(value: "Female", child: Text("Female")),
                                  ],
                                  onChanged: (val) {
                                    if (val != null) setState(() => _selectedGender = val);
                                  },
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),

                    _buildInputLabel("Relationship to Elderly"),
                    SizedBox(
                      height: 50,
                      child: DropdownButtonFormField<String>(
                        initialValue: _selectedRelationship,
                        isExpanded: true,
                        icon: const Icon(Icons.keyboard_arrow_down, color: Color(0xFF6B7280)),
                        dropdownColor: const Color(0xFFFFFFFF),
                        menuMaxHeight: 200,
                        style: const TextStyle(fontSize: 15, color: Color(0xFF121C2A), fontFamily: 'Inter'),
                        decoration: InputDecoration(
                          hintText: "Select relationship",
                          hintStyle: const TextStyle(color: Color(0xFF6B7280), fontSize: 15),
                          prefixIcon: const UnconstrainedBox(child: Icon(Icons.account_tree_outlined, size: 20, color: Color(0xFF737784))),
                          filled: true,
                          fillColor: const Color(0xFFF8F9FF),
                          contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
                          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFFC3C6D5))),
                          focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                        ),
                        items: const [
                          DropdownMenuItem(value: "Son/Daughter", child: Text("Son / Daughter")),
                          DropdownMenuItem(value: "Caregiver", child: Text("Caregiver")),
                          DropdownMenuItem(value: "Spouse", child: Text("Spouse")),
                          DropdownMenuItem(value: "Other", child: Text("Other")),
                        ],
                        onChanged: (val) => setState(() => _selectedRelationship = val),
                      ),
                    ),
                    const SizedBox(height: 20),

                    // 安全密码分割线
                    Row(
                      children: [
                        Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.3))),
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 12.0),
                          child: Text("SECURITY", style: TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFFC3C6D5), letterSpacing: 1.2)),
                        ),
                        Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.3))),
                      ],
                    ),
                    const SizedBox(height: 16),
                    _buildInputLabel("Password"),
                    _buildTextField(controller: _passwordController, hint: "••••••••", icon: Icons.lock_outline, isObscure: true),
                    const SizedBox(height: 16),
                    _buildInputLabel("Confirm Password"),
                    _buildTextField(controller: _confirmPasswordController, hint: "••••••••", icon: Icons.lock_reset_outlined, isObscure: true),
                    const SizedBox(height: 30),
                    SizedBox(
                      width: double.infinity,
                      height: 45,
                      child: ElevatedButton(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF003C90), elevation: 2, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12))),
                        onPressed: () {
                          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Registration submitted!')));
                        },
                        child: const Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text('Register', style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600)),
                            SizedBox(width: 8),
                            Icon(Icons.arrow_forward, color: Colors.white, size: 16),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        const Text("Already have an account?  ", style: TextStyle(fontSize: 13, color: Color(0xFF434653))),
                        GestureDetector(
                          onTap: () => Navigator.pop(context),
                          child: const Text('Back to Login', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              Container(
                width: 350,
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(color: const Color(0xFFEFF4FF), border: Border.all(color: const Color(0xFF003C90).withValues(alpha: 0.1)), borderRadius: BorderRadius.circular(8)),
                child: const Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(Icons.info_outline, color: Color(0xFF003C90), size: 20),
                    SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text("Quick Setup", style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                          SizedBox(height: 4),
                          Text("Complete your family member's profile after registration to enable automated gait tracking and stroke risk alerts.", style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653), height: 1.4)),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildInputLabel(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6.0, left: 4.0),
      child: Text(text, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
    );
  }

  Widget _buildTextField({required TextEditingController controller, required String hint, required IconData icon, bool isObscure = false, bool isNumber = false}) {
    return SizedBox(
      height: 50,
      child: TextField(
        controller: controller,
        obscureText: isObscure,
        keyboardType: isNumber ? TextInputType.number : TextInputType.text,
        style: const TextStyle(fontSize: 15, color: Color(0xFF121C2A)),
        decoration: InputDecoration(
          hintText: hint,
          hintStyle: const TextStyle(color: Color(0xFF6B7280), fontSize: 15),
          prefixIcon: UnconstrainedBox(child: Icon(icon, size: 20, color: const Color(0xFF737784))),
          filled: true,
          fillColor: const Color(0xFFF8F9FF),
          contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFFC3C6D5))),
          focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
        ),
      ),
    );
  }
}
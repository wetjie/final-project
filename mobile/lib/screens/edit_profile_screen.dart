import 'package:flutter/material.dart';

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen({super.key});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  final TextEditingController _nameController = TextEditingController(text: "John Tan");
  final TextEditingController _emailController = TextEditingController(text: "john.tan@example.com");
  final TextEditingController _phoneController = TextEditingController(text: "+6012-345 678");

  final TextEditingController _elderNameController = TextEditingController(text: "Ah Hock Tan");
  final TextEditingController _elderAgeController = TextEditingController(text: "72");
  String _selectedGender = "Male";
  String _selectedRelationship = "Son/Daughter";

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFFF5F3F3),
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: 0.05),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back, color: Color(0xFF434653)),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text(
          'Edit Profile',
          style: TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.w700,
            color: Color(0xFF003C90),
            letterSpacing: -0.7,
          ),
        ),
      ),
      body: Stack(
        children: [
          Container(
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [Color(0xFFEBF3FE), Color(0xFFF8F9FF)],
              ),
            ),
          ),
          Positioned.fill(child: CustomPaint(painter: BackgroundWavePainter())),
          SingleChildScrollView(
            physics: const BouncingScrollPhysics(),
            padding: const EdgeInsets.all(16.0),
            child: Column(
              children: [
                Center(
                  child: SizedBox(
                    width: 120,
                    height: 120,
                    child: Stack(
                      alignment: Alignment.center,
                      children: [
                        Container(
                          width: 120,
                          height: 120,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: Colors.blue.shade100,
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(120),
                            child: Image.asset(
                              'lib/assets/images.png',
                              fit: BoxFit.cover,
                              errorBuilder: (ctx, err, stack) => const Icon(Icons.person, size: 60, color: Color(0xFF003C90)),
                            ),
                          ),
                        ),
                        Positioned(
                          right: 0,
                          bottom: 0,
                          child: GestureDetector(
                            onTap: () {
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(content: Text('Change photo clicked!')),
                              );
                            },
                            child: Container(
                              width: 36,
                              height: 36,
                              decoration: BoxDecoration(
                                color: const Color(0xFF003C90),
                                shape: BoxShape.circle,
                                border: Border.all(color: Colors.white, width: 2),
                              ),
                              child: const Icon(Icons.camera_alt, color: Colors.white, size: 18),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 24),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFEDEEF2)),
                    borderRadius: BorderRadius.circular(16),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _buildInputLabel("Full Name"),
                      _buildTextField(controller: _nameController, hint: "Enter your full name", icon: Icons.person_outline),
                      const SizedBox(height: 16),
                      _buildInputLabel("Email Address"),
                      _buildTextField(controller: _emailController, hint: "name@example.com", icon: Icons.email_outlined),
                      const SizedBox(height: 16),
                      _buildInputLabel("Phone Number"),
                      _buildTextField(controller: _phoneController, hint: "+6012-345 678", icon: Icons.phone_outlined),
                      const SizedBox(height: 24),
                      Row(
                        children: [
                          Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.4))),
                          const Padding(
                            padding: EdgeInsets.symmetric(horizontal: 12.0),
                            child: Text(
                              "---- ELDER ----",
                              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF003C90), letterSpacing: 1.5),
                            ),
                          ),
                          Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5).withValues(alpha: 0.4))),
                        ],
                      ),
                      const SizedBox(height: 20),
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
                          dropdownColor: Colors.white,
                          menuMaxHeight: 200,
                          style: const TextStyle(fontSize: 15, color: Color(0xFF121C2A), fontFamily: 'Inter'),
                          decoration: InputDecoration(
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
                          onChanged: (val) {
                            if (val != null) setState(() => _selectedRelationship = val);
                          },
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 32),
                SizedBox(
                  width: double.infinity,
                  height: 52,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF003C90),
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    onPressed: () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Profile & Elderly info updated successfully!')),
                      );
                      Navigator.pop(context);
                    },
                    child: const Text(
                      'Save Changes',
                      style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInputLabel(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6.0, left: 4.0),
      child: Text(text, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
    );
  }

  Widget _buildTextField({required TextEditingController controller, required String hint, required IconData icon, bool isNumber = false}) {
    return SizedBox(
      height: 50,
      child: TextField(
        controller: controller,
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

class BackgroundWavePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint1 = Paint()
      ..color = const Color(0xFF003C90).withValues(alpha: 0.04)
      ..style = PaintingStyle.fill;
    final paint2 = Paint()
      ..color = const Color(0xFF003C90).withValues(alpha: 0.02)
      ..style = PaintingStyle.fill;

    final path1 = Path();
    path1.moveTo(0, size.height * 0.12);
    path1.cubicTo(size.width * 0.35, size.height * 0.02, size.width * 0.65, size.height * 0.22, size.width, size.height * 0.10);
    path1.lineTo(size.width, 0);
    path1.lineTo(0, 0);
    path1.close();

    final path2 = Path();
    path2.moveTo(0, size.height * 0.20);
    path2.cubicTo(size.width * 0.4, size.height * 0.28, size.width * 0.75, size.height * 0.08, size.width, size.height * 0.18);
    path2.lineTo(size.width, 0);
    path2.lineTo(0, 0);
    path2.close();

    canvas.drawPath(path2, paint2);
    canvas.drawPath(path1, paint1);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
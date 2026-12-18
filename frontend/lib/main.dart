import 'package:flutter/material.dart';

import 'core/theme/app_theme.dart';
import 'features/dashboard/screens/splash_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const HandaanApp());
}

class HandaanApp extends StatelessWidget {
  const HandaanApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Handaan',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      home: const SplashScreen(),
    );
  }
}

import 'package:material_ui/material_ui.dart';

abstract final class AppTheme {
  static final ThemeData light = ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(
      seedColor: const Color(0xFF006D77),
      brightness: Brightness.light,
    ),
    scaffoldBackgroundColor: const Color(0xFFF8FAFA),
    appBarTheme: const AppBarTheme(
      backgroundColor: Color(0xFFF8FAFA),
      foregroundColor: Color(0xFF17324D),
      elevation: 0,
    ),
  );
}

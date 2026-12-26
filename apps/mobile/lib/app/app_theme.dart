import 'package:material_ui/material_ui.dart';

abstract final class AppColors {
  static const Color teal = Color(0xFF006D77);
  static const Color tealSoft = Color(0xFFA9DAD6);
  static const Color tealPale = Color(0xFFDDEFED);
  static const Color ink = Color(0xFF0E2A2E);
  static const Color inkSecondary = Color(0xFF3F5A5E);
  static const Color logoAccent = Color(0xFF7FD1CB);
  static const Color trackNeutral = Color(0xFF6F8A8D);

  /// Hanya untuk tanda bahaya dan arahan ke IGD.
  static const Color danger = Color(0xFFC5162E);
}

abstract final class AppTheme {
  static final ThemeData light = ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(
      seedColor: AppColors.teal,
      primary: AppColors.teal,
      onPrimary: Colors.white,
      primaryContainer: AppColors.tealPale,
      onPrimaryContainer: AppColors.ink,
      secondaryContainer: AppColors.tealSoft,
      onSecondaryContainer: AppColors.ink,
      surface: Colors.white,
      onSurface: AppColors.ink,
      onSurfaceVariant: AppColors.inkSecondary,
      outline: AppColors.trackNeutral,
      error: AppColors.danger,
    ),
    scaffoldBackgroundColor: Colors.white,
    appBarTheme: const AppBarTheme(
      backgroundColor: Colors.white,
      foregroundColor: AppColors.ink,
      elevation: 0,
      titleTextStyle: TextStyle(
        color: AppColors.ink,
        fontSize: 20,
        fontWeight: FontWeight.w700,
      ),
    ),
    // Kesalahan isian memakai warna tinta, karena merah hanya untuk tanda bahaya.
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: AppColors.tealPale,
      contentPadding: EdgeInsets.all(16),
      helperStyle: TextStyle(color: AppColors.inkSecondary, fontSize: 14),
      helperMaxLines: 3,
      errorStyle: TextStyle(
        color: AppColors.ink,
        fontSize: 14,
        fontWeight: FontWeight.w700,
      ),
      errorMaxLines: 3,
      enabledBorder: _fieldBorder,
      focusedBorder: _activeFieldBorder,
      errorBorder: _activeFieldBorder,
      focusedErrorBorder: _activeFieldBorder,
      disabledBorder: UnderlineInputBorder(
        borderRadius: BorderRadius.zero,
        borderSide: BorderSide(color: AppColors.tealSoft, width: 2),
      ),
    ),
  );

  static const _fieldBorder = UnderlineInputBorder(
    borderRadius: BorderRadius.zero,
    borderSide: BorderSide(color: AppColors.teal, width: 2),
  );

  static const _activeFieldBorder = UnderlineInputBorder(
    borderRadius: BorderRadius.zero,
    borderSide: BorderSide(color: AppColors.ink, width: 3),
  );
}

import 'package:material_ui/material_ui.dart';

import '../accessibility/a11y_constants.dart';

/// High-contrast dark palette. Every foreground/background pair used for
/// text must meet WCAG AAA (>= 7:1); enforced by test/core/theme_test.dart.
abstract final class VizhiColors {
  static const Color background = Color(0xFF000000);
  static const Color surface = Color(0xFF121212);
  static const Color onBackground = Color(0xFFFFFFFF);
  static const Color primary = Color(0xFFFFD600);
  static const Color onPrimary = Color(0xFF000000);
  static const Color danger = Color(0xFFFF8A80);
  static const Color onDanger = Color(0xFF000000);
  static const Color focus = Color(0xFF00E5FF);
}

abstract final class VizhiTheme {
  static ThemeData highContrastDark() {
    const scheme = ColorScheme(
      brightness: Brightness.dark,
      primary: VizhiColors.primary,
      onPrimary: VizhiColors.onPrimary,
      secondary: VizhiColors.focus,
      onSecondary: VizhiColors.onPrimary,
      error: VizhiColors.danger,
      onError: VizhiColors.onDanger,
      surface: VizhiColors.surface,
      onSurface: VizhiColors.onBackground,
    );
    const minSize = Size(A11y.minTouchTarget, A11y.minTouchTarget);
    return ThemeData(
      colorScheme: scheme,
      scaffoldBackgroundColor: VizhiColors.background,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      visualDensity: VisualDensity.standard,
      focusColor: VizhiColors.focus,
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          minimumSize: minSize,
          backgroundColor: VizhiColors.primary,
          foregroundColor: VizhiColors.onPrimary,
          textStyle: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(minimumSize: minSize),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(minimumSize: minSize),
      ),
    );
  }
}

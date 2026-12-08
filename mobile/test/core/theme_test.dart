import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:vizhi/core/accessibility/a11y_constants.dart';
import 'package:vizhi/core/accessibility/contrast.dart';
import 'package:vizhi/core/theme/app_theme.dart';

void main() {
  final theme = VizhiTheme.highContrastDark();
  final scheme = theme.colorScheme;

  final pairs = <String, (Color, Color)>{
    'onSurface/surface': (scheme.onSurface, scheme.surface),
    'onSurface/background': (scheme.onSurface, theme.scaffoldBackgroundColor),
    'onPrimary/primary': (scheme.onPrimary, scheme.primary),
    'onError/error': (scheme.onError, scheme.error),
    'primary/background': (scheme.primary, theme.scaffoldBackgroundColor),
    'focus/background': (VizhiColors.focus, theme.scaffoldBackgroundColor),
  };

  for (final entry in pairs.entries) {
    test('${entry.key} meets WCAG AAA (>= 7:1)', () {
      final (fg, bg) = entry.value;
      expect(
        contrastRatio(fg, bg),
        greaterThanOrEqualTo(A11y.aaaNormalTextContrast),
      );
    });
  }

  test('button themes enforce the 56dp minimum touch target', () {
    final min = theme.elevatedButtonTheme.style!.minimumSize!.resolve({})!;
    expect(min.width, greaterThanOrEqualTo(A11y.minTouchTarget));
    expect(min.height, greaterThanOrEqualTo(A11y.minTouchTarget));
    final tMin = theme.textButtonTheme.style!.minimumSize!.resolve({})!;
    expect(tMin.height, greaterThanOrEqualTo(A11y.minTouchTarget));
    final iMin = theme.iconButtonTheme.style!.minimumSize!.resolve({})!;
    expect(iMin.height, greaterThanOrEqualTo(A11y.minTouchTarget));
  });
}

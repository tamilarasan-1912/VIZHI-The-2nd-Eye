import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:vizhi/core/accessibility/contrast.dart';

void main() {
  test('black on white is the WCAG maximum of 21:1', () {
    expect(
      contrastRatio(const Color(0xFF000000), const Color(0xFFFFFFFF)),
      closeTo(21.0, 0.01),
    );
  });

  test('identical colours have a ratio of 1:1', () {
    expect(
      contrastRatio(const Color(0xFF777777), const Color(0xFF777777)),
      closeTo(1.0, 1e-9),
    );
  });

  test('ratio is symmetric', () {
    const a = Color(0xFF336699);
    const b = Color(0xFFEEDDCC);
    expect(contrastRatio(a, b), closeTo(contrastRatio(b, a), 1e-12));
  });
}

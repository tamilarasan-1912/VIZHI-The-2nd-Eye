import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:vizhi/app.dart';

void main() {
  testWidgets('app boots and exposes an honest status to screen readers', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    await tester.pumpWidget(const ProviderScope(child: VizhiApp()));

    expect(find.bySemanticsLabel('VIZHI'), findsOneWidget);
    expect(
      find.bySemanticsLabel(BootstrapScreen.statusMessage),
      findsOneWidget,
    );
    await expectLater(tester, meetsGuideline(textContrastGuideline));
    handle.dispose();
  });

  testWidgets(
    'status message stays fully readable at 200% text on a small landscape '
    'screen',
    (tester) async {
      tester.view.physicalSize = const Size(568, 320);
      tester.view.devicePixelRatio = 1;
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

      await tester.pumpWidget(const ProviderScope(child: VizhiApp()));
      expect(tester.takeException(), isNull);

      final message = find.text(BootstrapScreen.statusMessage);
      await tester.scrollUntilVisible(message, 50);
      await tester.drag(
        find.byType(SingleChildScrollView),
        const Offset(0, -2000),
      );
      await tester.pumpAndSettle();
      final viewport = tester.getRect(find.byType(SingleChildScrollView));
      expect(
        tester.getRect(message).bottom,
        lessThanOrEqualTo(viewport.bottom),
      );
    },
  );
}

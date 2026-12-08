import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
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
}

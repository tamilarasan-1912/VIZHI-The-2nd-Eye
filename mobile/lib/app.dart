import 'package:material_ui/material_ui.dart';

import 'core/accessibility/a11y_constants.dart';
import 'core/theme/app_theme.dart';

/// Root widget. Routes and the 14 product screens are added in Phase 6;
/// until then the app boots into [BootstrapScreen], which states plainly
/// that no assistive features are available yet.
class VizhiApp extends StatelessWidget {
  const VizhiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'VIZHI',
      debugShowCheckedModeBanner: false,
      theme: VizhiTheme.highContrastDark(),
      darkTheme: VizhiTheme.highContrastDark(),
      themeMode: ThemeMode.dark,
      home: const BootstrapScreen(),
    );
  }
}

class BootstrapScreen extends StatelessWidget {
  const BootstrapScreen({super.key});

  static const String statusMessage =
      'VIZHI is in development. Assistive features are not available yet. '
      'Do not rely on this build for mobility or safety.';

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) => SingleChildScrollView(
            padding: const EdgeInsets.all(A11y.screenPadding),
            child: ConstrainedBox(
              constraints: BoxConstraints(
                minHeight: (constraints.maxHeight - 2 * A11y.screenPadding)
                    .clamp(0, double.infinity),
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Semantics(
                    header: true,
                    child: Text('VIZHI', style: textTheme.displayMedium),
                  ),
                  const SizedBox(height: A11y.screenPadding),
                  Semantics(
                    liveRegion: true,
                    child: Text(statusMessage, style: textTheme.titleLarge),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

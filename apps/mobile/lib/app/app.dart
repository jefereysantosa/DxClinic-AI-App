import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/features/onboarding/presentation/app_bootstrap_page.dart';
import 'package:material_ui/material_ui.dart';

class DxClinicApp extends StatelessWidget {
  const DxClinicApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DxClinic',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      home: const AppBootstrapPage(),
    );
  }
}

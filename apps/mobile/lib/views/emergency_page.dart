import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/error_banner.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

class EmergencyPage extends StatefulWidget {
  const EmergencyPage({super.key});

  @override
  State<EmergencyPage> createState() => _EmergencyPageState();
}

class _EmergencyPageState extends State<EmergencyPage> {
  bool _callFailed = false;

  Future<void> _call() async {
    var opened = false;
    try {
      opened = await launchUrl(Uri(scheme: 'tel', path: '119'));
    } on Exception catch (error) {
      debugPrint('Gagal membuka telepon: $error');
    }
    if (mounted) setState(() => _callFailed = !opened);
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        body: CustomScrollView(
          slivers: [
            SliverFillRemaining(
              hasScrollBody: false,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(
                    child: ColoredBox(
                      color: AppColors.danger,
                      child: SafeArea(
                        bottom: false,
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.end,
                            children: [
                              FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Text(
                                  'IGD',
                                  style: textTheme.displayLarge?.copyWith(
                                    color: Colors.white,
                                    fontSize: 144,
                                    fontWeight: FontWeight.w800,
                                    height: 1,
                                  ),
                                ),
                              ),
                              const SizedBox(height: 16),
                              Text(
                                'Pergi sekarang',
                                style: textTheme.headlineMedium?.copyWith(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Anda menandai tanda bahaya.',
                          style: textTheme.bodyLarge?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        Text(
                          'Telaah dihentikan karena ini perlu ditangani '
                          'langsung. Minta orang lain menemani Anda.',
                          style: textTheme.bodyLarge,
                        ),
                        const SizedBox(height: 16),
                        Text(
                          'Kalau 119 tidak tersambung, langsung ke IGD '
                          'terdekat.',
                          style: textTheme.bodyLarge,
                        ),
                      ],
                    ),
                  ),
                  if (_callFailed)
                    const ErrorBanner(
                      'Perangkat ini tidak bisa menelepon. Hubungi 119 dari '
                      'telepon lain.',
                    ),
                  MediaQuery.removePadding(
                    context: context,
                    removeBottom: true,
                    child: ActionRow(
                      label: 'Telepon 119',
                      color: AppColors.ink,
                      foregroundColor: Colors.white,
                      icon: Icons.phone_outlined,
                      onPressed: _call,
                    ),
                  ),
                  SafeArea(
                    top: false,
                    child: Align(
                      alignment: Alignment.centerLeft,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 8,
                        ),
                        child: TextButton(
                          onPressed: () => Navigator.of(context).pop(),
                          child: Text(
                            'Salah pilih? Kembali',
                            style: textTheme.titleMedium?.copyWith(
                              color: AppColors.ink,
                              fontWeight: FontWeight.w700,
                              decoration: TextDecoration.underline,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

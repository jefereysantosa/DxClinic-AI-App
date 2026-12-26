import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/consent_view_model.dart';
import 'package:dxclinic_mobile/views/complaint_page.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:material_ui/material_ui.dart';

class ConsentPage extends StatefulWidget {
  const ConsentPage({this.service, super.key});

  final CaseService? service;

  @override
  State<ConsentPage> createState() => _ConsentPageState();
}

class _ConsentPageState extends State<ConsentPage> {
  static const _points = [
    'Tidak memberi diagnosis, resep, atau dosis obat.',
    'Cerita Anda diolah oleh AI, dan AI bisa salah.',
    'Jangan tulis nama atau nomor identitas.',
  ];

  late final _viewModel = ConsentViewModel(widget.service ?? CaseService());

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  Future<void> _continue() async {
    final clinicCase = await _viewModel.submit();
    if (clinicCase == null || !mounted) return;
    await Navigator.of(context).pushReplacement(
      MaterialPageRoute<void>(builder: (_) => const ComplaintPage()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(title: const Text('Sebelum mulai')),
      body: ListView(
        children: [
          ColoredBox(
            color: AppColors.teal,
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(
                'DxClinic membantu Anda bertanya, bukan menggantikan dokter',
                style: textTheme.headlineSmall?.copyWith(
                  color: Colors.white,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final (index, point) in _points.indexed) ...[
                  if (index > 0)
                    const Divider(height: 1, color: AppColors.tealSoft),
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 20),
                    child: Text(point, style: textTheme.bodyLarge),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
      bottomNavigationBar: ListenableBuilder(
        listenable: _viewModel,
        builder: (context, _) => Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (_viewModel.errorMessage case final message?)
              Semantics(
                liveRegion: true,
                child: ColoredBox(
                  color: AppColors.tealPale,
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(message, style: textTheme.bodyLarge),
                  ),
                ),
              ),
            Material(
              color: AppColors.teal,
              child: CheckboxListTile(
                value: _viewModel.agreed,
                onChanged: _viewModel.isLoading
                    ? null
                    : (value) => _viewModel.setAgreed(value ?? false),
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 24,
                  vertical: 8,
                ),
                title: Text(
                  'Saya mengerti dan setuju',
                  style: textTheme.titleMedium?.copyWith(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                activeColor: Colors.white,
                checkColor: AppColors.teal,
                side: const BorderSide(color: Colors.white, width: 2),
              ),
            ),
            ActionRow(
              label: 'Lanjut',
              color: _viewModel.canContinue || _viewModel.isLoading
                  ? AppColors.ink
                  : AppColors.inkSecondary,
              foregroundColor: Colors.white,
              isLoading: _viewModel.isLoading,
              onPressed: _viewModel.canContinue ? _continue : null,
            ),
          ],
        ),
      ),
    );
  }
}

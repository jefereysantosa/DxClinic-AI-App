import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/second_opinion_brief.dart';
import 'package:dxclinic_mobile/services/brief_pdf_service.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/summary_view_model.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/error_banner.dart';
import 'package:dxclinic_mobile/views/widgets/failed_view.dart';
import 'package:dxclinic_mobile/views/widgets/title_panel.dart';
import 'package:material_ui/material_ui.dart';

class SummaryPage extends StatefulWidget {
  const SummaryPage({
    required this.service,
    required this.clinicCase,
    this.pdfService,
    super.key,
  });

  final CaseService service;
  final ClinicCase clinicCase;
  final BriefPdfService? pdfService;

  @override
  State<SummaryPage> createState() => _SummaryPageState();
}

class _SummaryPageState extends State<SummaryPage> {
  late final _viewModel = SummaryViewModel(
    widget.service,
    widget.clinicCase,
    widget.pdfService ?? BriefPdfService(),
  )..load();

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: _viewModel,
      builder: (context, _) => Scaffold(
        appBar: AppBar(title: const Text('Ringkasan')),
        body: switch (_viewModel.brief) {
          final brief? => _BriefView(brief, viewModel: _viewModel),
          null when _viewModel.errorMessage != null => FailedView(
            message: _viewModel.errorMessage!,
            onRetry: _viewModel.load,
          ),
          null => const Center(
            child: CircularProgressIndicator(
              semanticsLabel: 'Menyiapkan ringkasan',
            ),
          ),
        },
      ),
    );
  }
}

class _BriefView extends StatelessWidget {
  const _BriefView(this.brief, {required this.viewModel});

  final SecondOpinionBrief brief;
  final SummaryViewModel viewModel;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TitlePanel(
                  title: 'Tunjukkan ini ke dokter',
                  subtitle: brief.patient,
                ),
                Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      for (final section in brief.sections) ...[
                        Semantics(
                          header: true,
                          child: Text(
                            section.title,
                            style: textTheme.titleSmall?.copyWith(
                              color: AppColors.teal,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        const SizedBox(height: 4),
                        for (final line in section.lines)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 4),
                            child: Text(line, style: textTheme.bodyLarge),
                          ),
                        const SizedBox(height: 16),
                      ],
                      Text(
                        '${brief.footer}\n\nUntuk menyimpan ke HP, pilih "Simpan '
                        'sebagai PDF" di layar berikutnya.',
                        style: textTheme.bodyMedium?.copyWith(
                          color: AppColors.inkSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        if (viewModel.errorMessage case final message?) ErrorBanner(message),
        ActionRow(
          label: brief.result.isAbstained
              ? 'Simpan catatan'
              : 'Simpan ringkasan',
          color: AppColors.ink,
          foregroundColor: Colors.white,
          icon: Icons.file_download_outlined,
          isLoading: viewModel.isSaving,
          onPressed: viewModel.isSaving ? null : viewModel.save,
        ),
      ],
    );
  }
}

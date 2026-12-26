import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/result_view_model.dart';
import 'package:dxclinic_mobile/views/abstain_view.dart';
import 'package:dxclinic_mobile/views/dual_pass_page.dart';
import 'package:dxclinic_mobile/views/summary_page.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/title_panel.dart';
import 'package:material_ui/material_ui.dart';

class ResultPage extends StatefulWidget {
  const ResultPage({
    required this.service,
    required this.clinicCase,
    super.key,
  });

  final CaseService service;
  final ClinicCase clinicCase;

  @override
  State<ResultPage> createState() => _ResultPageState();
}

class _ResultPageState extends State<ResultPage> {
  late final _viewModel = ResultViewModel(widget.service, widget.clinicCase)
    ..load();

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
        appBar: AppBar(title: const Text('Hasil telaah')),
        body: switch (_viewModel.result) {
          final result? when result.isAbstained => const AbstainView(),
          final result? => _ResultView(result),
          null when _viewModel.errorMessage != null => _FailedView(
            message: _viewModel.errorMessage!,
            onRetry: _viewModel.load,
          ),
          null => const Center(
            child: CircularProgressIndicator(
              semanticsLabel: 'Menelaah keluhan',
            ),
          ),
        },
      ),
    );
  }
}

class _FailedView extends StatelessWidget {
  const _FailedView({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: Text(message, style: Theme.of(context).textTheme.bodyLarge),
          ),
        ),
        ActionRow(
          label: 'Coba lagi',
          color: AppColors.ink,
          foregroundColor: Colors.white,
          icon: Icons.refresh,
          onPressed: onRetry,
        ),
      ],
    );
  }
}

class _ResultView extends StatelessWidget {
  const _ResultView(this.result);

  static const _rowColors = [AppColors.tealSoft, AppColors.tealPale];

  final AnalysisResult result;

  @override
  Widget build(BuildContext context) {
    final reflection = result.reflection;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TitlePanel(
                  title: 'Ini bukan diagnosis',
                  subtitle:
                      '${result.differentials.length} kemungkinan untuk '
                      'ditanyakan',
                ),
                for (final (index, item) in result.differentials.indexed)
                  _DifferentialRow(
                    item,
                    color: index < _rowColors.length
                        ? _rowColors[index]
                        : Colors.white,
                  ),
                Padding(
                  padding: const EdgeInsets.all(24),
                  // shortcut: hapus kalimat data contoh saat model AI tersambung.
                  child: Text(
                    'Lainnya: skor ${result.otherScore}. Skor model, bukan '
                    'peluang Anda sakit. Skor ini masih data contoh.',
                    style: Theme.of(context).textTheme.bodyMedium
                        ?.copyWith(color: AppColors.inkSecondary),
                  ),
                ),
              ],
            ),
          ),
        ),
        ActionRow(
          label: reflection == null ? 'Buat ringkasan' : 'Bandingkan',
          color: AppColors.ink,
          foregroundColor: Colors.white,
          onPressed: () => Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) => reflection == null
                  ? const SummaryPage()
                  : DualPassPage(reflection: reflection),
            ),
          ),
        ),
      ],
    );
  }
}

class _DifferentialRow extends StatelessWidget {
  const _DifferentialRow(this.item, {required this.color});

  final Differential item;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return ColoredBox(
      color: color,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 16,
              children: [
                Text(
                  item.disease,
                  style: textTheme.titleLarge?.copyWith(
                    fontWeight: FontWeight.w800,
                  ),
                ),
                Text(
                  'Skor ${item.score}',
                  style: textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
            if (item.evidenceFor.isNotEmpty)
              _evidence(
                Icons.add,
                'Mendukung',
                item.evidenceFor,
                textTheme.bodyLarge,
              ),
            if (item.evidenceAgainst.isNotEmpty)
              _evidence(
                Icons.remove,
                'Tidak mendukung',
                item.evidenceAgainst,
                textTheme.bodyLarge,
              ),
          ],
        ),
      ),
    );
  }

  Widget _evidence(
    IconData icon,
    String meaning,
    List<String> texts,
    TextStyle? style,
  ) => Padding(
    padding: const EdgeInsets.only(top: 8),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, color: AppColors.ink, semanticLabel: meaning),
        const SizedBox(width: 12),
        Expanded(child: Text(texts.join(', '), style: style)),
      ],
    ),
  );
}

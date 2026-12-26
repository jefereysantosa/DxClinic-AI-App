import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/findings_view_model.dart';
import 'package:dxclinic_mobile/views/finding_sheet.dart';
import 'package:dxclinic_mobile/views/question_page.dart';
import 'package:dxclinic_mobile/views/result_page.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:material_ui/material_ui.dart';

class FindingsPage extends StatefulWidget {
  const FindingsPage({
    required this.service,
    required this.clinicCase,
    required this.findings,
    super.key,
  });

  final CaseService service;
  final ClinicCase clinicCase;
  final List<Finding> findings;

  @override
  State<FindingsPage> createState() => _FindingsPageState();
}

class _FindingsPageState extends State<FindingsPage> {
  late final _viewModel = FindingsViewModel(
    widget.service,
    widget.clinicCase,
    widget.findings,
  );

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  Future<void> _edit(int index) async {
    final corrected = await FindingSheet.open(
      context,
      _viewModel.findings[index],
    );
    if (corrected != null && mounted) _viewModel.replace(index, corrected);
  }

  Future<void> _confirm() async {
    if (!await _viewModel.confirm() || !mounted) return;
    final question = _viewModel.firstQuestion;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => question == null
            ? ResultPage(service: widget.service, clinicCase: widget.clinicCase)
            : QuestionPage(
                service: widget.service,
                clinicCase: widget.clinicCase,
                question: question,
              ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return ListenableBuilder(
      listenable: _viewModel,
      builder: (context, _) => StepPage(
        title: 'Periksa temuan',
        step: 5,
        question: 'Apakah ini sudah benar?',
        actionLabel: 'Sudah benar',
        isLoading: _viewModel.isLoading,
        errorMessage: _viewModel.errorMessage,
        onNext: _confirm,
        children: [
          for (final (index, finding) in _viewModel.findings.indexed) ...[
            const Divider(height: 1, color: AppColors.tealSoft),
            ListTile(
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 24,
                vertical: 8,
              ),
              onTap: _viewModel.isLoading ? null : () => _edit(index),
              title: Text(
                finding.label,
                style: textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              subtitle: finding.isPresent
                  ? Text(
                      finding.duration ?? 'Lama belum disebut',
                      style: textTheme.bodyMedium?.copyWith(
                        color: AppColors.inkSecondary,
                      ),
                    )
                  : null,
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    finding.isPresent ? 'Ada' : 'Tidak',
                    style: textTheme.titleMedium?.copyWith(
                      color: AppColors.teal,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(width: 12),
                  const Icon(
                    Icons.edit_outlined,
                    color: AppColors.ink,
                    semanticLabel: 'Ubah',
                  ),
                ],
              ),
            ),
          ],
          const Divider(height: 1, color: AppColors.tealSoft),
          Padding(
            padding: const EdgeInsets.all(24),
            // shortcut: ganti dengan "AI mengambil daftar ini dari cerita Anda." saat ekstraksi LLM tersambung.
            child: Text(
              'Ini masih data contoh, belum dibaca dari cerita Anda. Ubah '
              'kalau ada yang salah.',
              style: textTheme.bodyMedium?.copyWith(
                color: AppColors.inkSecondary,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

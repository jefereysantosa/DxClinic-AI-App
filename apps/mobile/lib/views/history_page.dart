import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:dxclinic_mobile/views/diagnosis_page.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:material_ui/material_ui.dart';

class HistoryPage extends StatefulWidget {
  const HistoryPage({required this.viewModel, super.key});

  final IntakeViewModel viewModel;

  @override
  State<HistoryPage> createState() => _HistoryPageState();
}

class _HistoryPageState extends State<HistoryPage> {
  final _examResultsFocus = FocusNode();
  late bool _showExamResults = widget.viewModel.examResults.isNotEmpty;

  @override
  void dispose() {
    _examResultsFocus.dispose();
    super.dispose();
  }

  void _addExamResults() {
    setState(() => _showExamResults = true);
    _examResultsFocus.requestFocus();
  }

  @override
  Widget build(BuildContext context) {
    final viewModel = widget.viewModel;
    final textTheme = Theme.of(context).textTheme;

    return StepPage(
      title: 'Riwayat',
      step: 2,
      question: 'Ada riwayat yang perlu kami tahu?',
      onNext: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => DiagnosisPage(viewModel: viewModel),
        ),
      ),
      children: [
        _field(
          label: 'Penyakit yang pernah dialami',
          initialValue: viewModel.medicalHistory,
          onChanged: (value) => viewModel.medicalHistory = value,
        ),
        _field(
          label: 'Obat yang sedang diminum',
          initialValue: viewModel.medications,
          onChanged: (value) => viewModel.medications = value,
        ),
        if (_showExamResults)
          _field(
            label: 'Hasil pemeriksaan',
            initialValue: viewModel.examResults,
            onChanged: (value) => viewModel.examResults = value,
            focusNode: _examResultsFocus,
          )
        else ...[
          const Divider(height: 1, color: AppColors.tealSoft),
          ListTile(
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 24,
              vertical: 8,
            ),
            title: Text(
              'Tambah hasil pemeriksaan',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            trailing: const Icon(Icons.add, color: AppColors.ink),
            onTap: _addExamResults,
          ),
          const Divider(height: 1, color: AppColors.tealSoft),
        ],
        Padding(
          padding: const EdgeInsets.fromLTRB(24, 16, 24, 24),
          child: Text(
            'Semua boleh dikosongkan.',
            style: textTheme.bodyMedium?.copyWith(
              color: AppColors.inkSecondary,
            ),
          ),
        ),
      ],
    );
  }

  Widget _field({
    required String label,
    required String initialValue,
    required ValueChanged<String> onChanged,
    FocusNode? focusNode,
  }) => Padding(
    key: ValueKey(label),
    padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
    child: LabeledField(
      label: label,
      child: TextFormField(
        initialValue: initialValue,
        onChanged: onChanged,
        focusNode: focusNode,
        minLines: 1,
        maxLines: 5,
        maxLength: 1000,
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(counterText: ''),
      ),
    ),
  );
}

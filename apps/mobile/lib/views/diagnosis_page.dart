import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:dxclinic_mobile/views/red_flag_page.dart';
import 'package:dxclinic_mobile/views/widgets/check_row.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:dxclinic_mobile/views/widgets/info_box.dart';
import 'package:material_ui/material_ui.dart';

class DiagnosisPage extends StatelessWidget {
  const DiagnosisPage({required this.viewModel, super.key});

  final IntakeViewModel viewModel;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: viewModel,
      builder: (context, _) {
        final noDiagnosis = viewModel.noDiagnosis;

        return StepPage(
          title: 'Diagnosis awal',
          step: 3,
          question: 'Apa kata dokter sebelumnya?',
          onNext: () => Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) => RedFlagPage(viewModel: viewModel),
            ),
          ),
          children: [
            _field(
              label: 'Diagnosis dari dokter',
              value: viewModel.diagnosis,
              maxLength: 150,
              onChanged: (value) => viewModel.diagnosis = value,
              validator: viewModel.validateDiagnosis,
            ),
            _field(
              label: 'Kapan diperiksa (boleh kosong)',
              value: viewModel.diagnosisWhen,
              maxLength: 100,
              onChanged: (value) => viewModel.diagnosisWhen = value,
            ),
            const Divider(height: 1, color: AppColors.tealSoft),
            CheckRow(
              label: 'Belum ada diagnosis',
              value: noDiagnosis,
              onChanged: viewModel.setNoDiagnosis,
            ),
            InfoBox(
              noDiagnosis
                  ? 'Kalau belum ada, keluhan Anda tetap ditelaah, tetapi '
                        'tidak ada yang dibandingkan.'
                  : 'Keluhan Anda ditelaah dua kali: tanpa dan dengan '
                        'diagnosis ini. Lalu hasilnya dibandingkan.',
            ),
          ],
        );
      },
    );
  }

  Widget _field({
    required String label,
    required String value,
    required int maxLength,
    required ValueChanged<String> onChanged,
    FormFieldValidator<String>? validator,
  }) => Padding(
    padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
    child: LabeledField(
      label: label,
      child: TextFormField(
        // Isian tampak kosong saat "Belum ada diagnosis", lalu kembali saat dibatalkan.
        key: ValueKey(viewModel.noDiagnosis),
        initialValue: viewModel.noDiagnosis ? '' : value,
        enabled: !viewModel.noDiagnosis,
        onChanged: onChanged,
        validator: validator,
        maxLength: maxLength,
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(counterText: ''),
      ),
    ),
  );
}

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:dxclinic_mobile/views/red_flag_page.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:material_ui/material_ui.dart';

class DiagnosisPage extends StatelessWidget {
  const DiagnosisPage({required this.viewModel, super.key});

  final IntakeViewModel viewModel;

  Future<void> _submit(BuildContext context) async {
    if (!await viewModel.submit() || !context.mounted) return;
    await Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => const RedFlagPage()));
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return ListenableBuilder(
      listenable: viewModel,
      builder: (context, _) {
        final noDiagnosis = viewModel.noDiagnosis;

        return StepPage(
          title: 'Diagnosis awal',
          step: 3,
          question: 'Apa kata dokter sebelumnya?',
          isLoading: viewModel.isLoading,
          errorMessage: viewModel.errorMessage,
          onNext: () => _submit(context),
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
            Material(
              color: noDiagnosis ? AppColors.teal : Colors.white,
              child: CheckboxListTile(
                value: noDiagnosis,
                onChanged: viewModel.isLoading
                    ? null
                    : (value) => viewModel.setNoDiagnosis(value ?? false),
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 24,
                  vertical: 8,
                ),
                title: Text(
                  'Belum ada diagnosis',
                  style: textTheme.titleMedium?.copyWith(
                    color: noDiagnosis ? Colors.white : AppColors.ink,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                activeColor: Colors.white,
                checkColor: AppColors.teal,
                side: const BorderSide(color: AppColors.ink, width: 2),
              ),
            ),
            ColoredBox(
              color: AppColors.tealPale,
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Kenapa ditanya?',
                      style: textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      noDiagnosis
                          ? 'Kalau belum ada, keluhan Anda tetap ditelaah, '
                                'tetapi tidak ada yang dibandingkan.'
                          : 'Keluhan Anda ditelaah dua kali: tanpa dan dengan '
                                'diagnosis ini. Lalu hasilnya dibandingkan.',
                      style: textTheme.bodyLarge,
                    ),
                  ],
                ),
              ),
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
        enabled: !viewModel.noDiagnosis && !viewModel.isLoading,
        onChanged: onChanged,
        validator: validator,
        maxLength: maxLength,
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(counterText: ''),
      ),
    ),
  );
}

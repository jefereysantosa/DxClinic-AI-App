import 'dart:async';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:dxclinic_mobile/views/emergency_page.dart';
import 'package:dxclinic_mobile/views/findings_page.dart';
import 'package:dxclinic_mobile/views/widgets/check_row.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:material_ui/material_ui.dart';

class RedFlagPage extends StatelessWidget {
  const RedFlagPage({required this.viewModel, super.key});

  final IntakeViewModel viewModel;

  Future<void> _next(BuildContext context) async {
    if (viewModel.isEmergency) {
      // Arahan IGD tidak boleh menunggu server.
      unawaited(viewModel.submit());
      await _open(context, const EmergencyPage());
      return;
    }
    final findings = await viewModel.submit();
    if (findings == null || !context.mounted) return;
    await _open(
      context,
      FindingsPage(
        service: viewModel.service,
        clinicCase: viewModel.clinicCase,
        findings: findings,
      ),
    );
  }

  Future<void> _open(BuildContext context, Widget page) =>
      Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: viewModel,
      builder: (context, _) => StepPage(
        title: 'Tanda bahaya',
        step: 4,
        question: 'Apakah Anda mengalami ini sekarang?',
        isLoading: viewModel.isLoading,
        errorMessage: viewModel.errorMessage,
        onNext: () => _next(context),
        children: [
          FormField<void>(
            validator: (_) => viewModel.validateRedFlags(),
            builder: (field) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final flag in RedFlag.values) ...[
                  const Divider(height: 1, color: AppColors.tealSoft),
                  CheckRow(
                    label: flag.label,
                    value: viewModel.redFlags.contains(flag),
                    onChanged: viewModel.isLoading
                        ? null
                        : (value) {
                            viewModel.setRedFlag(flag, selected: value);
                            field.didChange(null);
                          },
                  ),
                ],
                const Divider(height: 1, color: AppColors.tealSoft),
                CheckRow(
                  label: 'Tidak ada',
                  value: viewModel.noRedFlags,
                  onChanged: viewModel.isLoading
                      ? null
                      : (value) {
                          viewModel.setNoRedFlags(value);
                          field.didChange(null);
                        },
                ),
                const Divider(height: 1, color: AppColors.tealSoft),
                if (field.errorText case final message?)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(24, 16, 24, 24),
                    child: Text(
                      message,
                      style: Theme.of(context).inputDecorationTheme.errorStyle,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

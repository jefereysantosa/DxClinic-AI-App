import 'dart:async';

import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/question.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/question_view_model.dart';
import 'package:dxclinic_mobile/views/emergency_page.dart';
import 'package:dxclinic_mobile/views/result_page.dart';
import 'package:dxclinic_mobile/views/widgets/choice_group.dart';
import 'package:dxclinic_mobile/views/widgets/choice_row.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:dxclinic_mobile/views/widgets/info_box.dart';
import 'package:material_ui/material_ui.dart';

class QuestionPage extends StatefulWidget {
  const QuestionPage({
    required this.service,
    required this.clinicCase,
    required this.question,
    super.key,
  });

  final CaseService service;
  final ClinicCase clinicCase;
  final Question question;

  @override
  State<QuestionPage> createState() => _QuestionPageState();
}

class _QuestionPageState extends State<QuestionPage> {
  late final _viewModel = QuestionViewModel(
    widget.service,
    widget.clinicCase,
    widget.question,
  );

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  Future<void> _next() async {
    if (_viewModel.isEmergency) {
      // Arahan IGD tidak boleh menunggu server.
      unawaited(_viewModel.next());
      await Navigator.of(context)
          .push(MaterialPageRoute<void>(builder: (_) => const EmergencyPage()));
      return;
    }
    if (!await _viewModel.next() || !mounted) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            ResultPage(service: widget.service, clinicCase: widget.clinicCase),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: _viewModel,
      builder: (context, _) {
        final question = _viewModel.question;

        return StepPage(
          // Pertanyaan baru memulai form dan posisi gulir dari awal.
          key: ValueKey(question.id),
          title: 'Pertanyaan ${question.orderNo}',
          step: 6,
          question: question.text,
          isLoading: _viewModel.isLoading,
          errorMessage: _viewModel.errorMessage,
          onNext: _next,
          children: [
            ChoiceGroup(
              validator: _viewModel.validateAnswer,
              builder: (changed) => [
                for (final answer in Answer.values)
                  ChoiceRow(
                    label: answer.label,
                    selected: _viewModel.answer == answer,
                    onSelected: _viewModel.isLoading
                        ? null
                        : () {
                            _viewModel.choose(answer);
                            changed();
                          },
                  ),
              ],
            ),
            const InfoBox(
              'Jawabannya membantu membedakan kemungkinan yang masih '
              'berdekatan.',
            ),
          ],
        );
      },
    );
  }
}

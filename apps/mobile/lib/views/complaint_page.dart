import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:dxclinic_mobile/views/history_page.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:dxclinic_mobile/views/widgets/step_page.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

class ComplaintPage extends StatefulWidget {
  const ComplaintPage({required this.clinicCase, this.service, super.key});

  static const routeName = 'keluhan';

  final ClinicCase clinicCase;
  final CaseService? service;

  @override
  State<ComplaintPage> createState() => _ComplaintPageState();
}

class _ComplaintPageState extends State<ComplaintPage> {
  late final _viewModel = IntakeViewModel(
    widget.service ?? CaseService(),
    widget.clinicCase,
  );

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return StepPage(
      title: 'Keluhan',
      step: 1,
      question: 'Apa yang Anda rasakan?',
      onNext: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => HistoryPage(viewModel: _viewModel),
        ),
      ),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              LabeledField(
                label: 'Ceritakan dengan bahasa sendiri',
                child: TextFormField(
                  onChanged: (value) => _viewModel.story = value,
                  validator: _viewModel.validateStory,
                  minLines: 5,
                  maxLines: 10,
                  maxLength: 5000,
                  textCapitalization: TextCapitalization.sentences,
                  decoration: const InputDecoration(
                    helperText: 'Sebutkan gejalanya dan sejak kapan.',
                    counterText: '',
                  ),
                ),
              ),
              const SizedBox(height: 24),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: LabeledField(
                      label: 'Usia',
                      child: TextFormField(
                        onChanged: (value) => _viewModel.age = value,
                        validator: _viewModel.validateAge,
                        keyboardType: TextInputType.number,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                          LengthLimitingTextInputFormatter(3),
                        ],
                        decoration: const InputDecoration(suffixText: 'tahun'),
                      ),
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: LabeledField(
                      label: 'Jenis kelamin',
                      child: DropdownButtonFormField<Sex>(
                        onChanged: (value) => _viewModel.sex = value,
                        validator: _viewModel.validateSex,
                        isExpanded: true,
                        style: Theme.of(context).textTheme.bodyLarge,
                        items: [
                          for (final sex in Sex.values)
                            DropdownMenuItem(
                              value: sex,
                              child: Text(sex.label),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }
}

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/choice_row.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:material_ui/material_ui.dart';

/// Lembar untuk memperbaiki satu gejala. Menutupnya tanpa Simpan membatalkan perubahan.
class FindingSheet extends StatefulWidget {
  const FindingSheet({required this.finding, super.key});

  final Finding finding;

  static Future<Finding?> open(BuildContext context, Finding finding) =>
      showModalBottomSheet<Finding>(
        context: context,
        isScrollControlled: true,
        useSafeArea: true,
        showDragHandle: true,
        backgroundColor: Colors.white,
        shape: const RoundedRectangleBorder(),
        builder: (_) => FindingSheet(finding: finding),
      );

  @override
  State<FindingSheet> createState() => _FindingSheetState();
}

class _FindingSheetState extends State<FindingSheet> {
  late bool _isPresent = widget.finding.isPresent;
  late String _duration = widget.finding.duration ?? '';

  void _save() {
    final duration = _duration.trim();
    Navigator.of(context).pop(
      widget.finding.corrected(
        isPresent: _isPresent,
        duration: _isPresent && duration.isNotEmpty ? duration : null,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
              child: Semantics(
                header: true,
                child: Text(
                  widget.finding.label,
                  style: Theme.of(context).textTheme.headlineSmall
                      ?.copyWith(fontWeight: FontWeight.w800),
                ),
              ),
            ),
            const Divider(height: 1, color: AppColors.tealSoft),
            ChoiceRow(
              label: 'Ada',
              selected: _isPresent,
              onSelected: () => setState(() => _isPresent = true),
            ),
            const Divider(height: 1, color: AppColors.tealSoft),
            ChoiceRow(
              label: 'Tidak',
              selected: !_isPresent,
              onSelected: () => setState(() => _isPresent = false),
            ),
            const Divider(height: 1, color: AppColors.tealSoft),
            if (_isPresent)
              Padding(
                padding: const EdgeInsets.all(24),
                child: LabeledField(
                  label: 'Sudah berapa lama (boleh kosong)',
                  child: TextFormField(
                    initialValue: _duration,
                    onChanged: (value) => _duration = value,
                    maxLength: 100,
                    decoration: const InputDecoration(counterText: ''),
                  ),
                ),
              )
            else
              const SizedBox(height: 24),
            ActionRow(
              label: 'Simpan',
              color: AppColors.ink,
              foregroundColor: Colors.white,
              icon: Icons.check,
              onPressed: _save,
            ),
          ],
        ),
      ),
    );
  }
}

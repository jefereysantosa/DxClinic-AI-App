import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Kumpulan pilihan selebar layar yang ikut diperiksa bersama form.
class ChoiceGroup extends StatelessWidget {
  const ChoiceGroup({
    required this.validator,
    required this.builder,
    super.key,
  });

  final String? Function() validator;

  /// `changed` dipanggil setelah pilihan berubah agar pesan salah ikut diperbarui.
  final List<Widget> Function(VoidCallback changed) builder;

  @override
  Widget build(BuildContext context) {
    const divider = Divider(height: 1, color: AppColors.tealSoft);

    return FormField<void>(
      validator: (_) => validator(),
      builder: (field) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final row in builder(() => field.didChange(null))) ...[
            divider,
            row,
          ],
          divider,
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
    );
  }
}

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:material_ui/material_ui.dart';

/// Isi layar saat data gagal dimuat, dengan tombol untuk mencoba lagi.
class FailedView extends StatelessWidget {
  const FailedView({required this.message, required this.onRetry, super.key});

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

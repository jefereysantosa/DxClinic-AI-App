import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Pilihan selebar layar yang menjadi teal saat dicentang.
class CheckRow extends StatelessWidget {
  const CheckRow({
    required this.label,
    required this.value,
    required this.onChanged,
    super.key,
  });

  final String label;
  final bool value;
  final ValueChanged<bool>? onChanged;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: value ? AppColors.teal : Colors.white,
      child: CheckboxListTile(
        value: value,
        onChanged: onChanged == null
            ? null
            : (value) => onChanged!(value ?? false),
        contentPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
        title: Text(
          label,
          style: Theme.of(context).textTheme.titleMedium?.copyWith(
            color: value ? Colors.white : AppColors.ink,
            fontWeight: FontWeight.w700,
          ),
        ),
        activeColor: Colors.white,
        checkColor: AppColors.teal,
        side: const BorderSide(color: AppColors.ink, width: 2),
      ),
    );
  }
}

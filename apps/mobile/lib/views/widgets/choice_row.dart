import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Satu pilihan dari beberapa jawaban, menjadi teal saat dipilih.
class ChoiceRow extends StatelessWidget {
  const ChoiceRow({
    required this.label,
    required this.selected,
    required this.onSelected,
    super.key,
  });

  final String label;
  final bool selected;
  final VoidCallback? onSelected;

  @override
  Widget build(BuildContext context) {
    final color = selected ? Colors.white : AppColors.ink;

    return Semantics(
      inMutuallyExclusiveGroup: true,
      checked: selected,
      child: Material(
        color: selected ? AppColors.teal : Colors.white,
        child: ListTile(
          onTap: onSelected,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 24,
            vertical: 8,
          ),
          title: Text(
            label,
            style: Theme.of(context).textTheme.titleMedium
                ?.copyWith(color: color, fontWeight: FontWeight.w700),
          ),
          trailing: Icon(
            selected ? Icons.check_circle : Icons.circle_outlined,
            color: color,
          ),
        ),
      ),
    );
  }
}

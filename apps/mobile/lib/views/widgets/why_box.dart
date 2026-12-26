import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Kotak penjelasan alasan sebuah pertanyaan diajukan.
class WhyBox extends StatelessWidget {
  const WhyBox(this.reason, {super.key});

  final String reason;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return ColoredBox(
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
            Text(reason, style: textTheme.bodyLarge),
          ],
        ),
      ),
    );
  }
}

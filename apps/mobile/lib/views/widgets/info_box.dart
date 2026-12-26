import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Kotak penjelasan selebar layar.
class InfoBox extends StatelessWidget {
  const InfoBox(this.text, {this.title = 'Kenapa ditanya?', super.key});

  final String text;
  final String title;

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
              title,
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 8),
            Text(text, style: textTheme.bodyLarge),
          ],
        ),
      ),
    );
  }
}

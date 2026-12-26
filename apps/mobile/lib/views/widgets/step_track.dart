import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Jalur kemajuan bergaya peta MRT: selesai penuh, langkah sekarang berlubang.
class StepTrack extends StatelessWidget {
  const StepTrack({required this.step, super.key});

  static const _total = 6;

  final int step;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            for (var i = 1; i <= _total; i++) ...[
              if (i > 1)
                Expanded(
                  child: ColoredBox(
                    color: i <= step ? AppColors.teal : AppColors.tealSoft,
                    child: const SizedBox(height: 5),
                  ),
                ),
              Container(
                width: 18,
                height: 18,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: i < step ? AppColors.teal : Colors.white,
                  border: Border.all(
                    color: i <= step ? AppColors.teal : AppColors.tealSoft,
                    width: 4,
                  ),
                ),
              ),
            ],
          ],
        ),
        const SizedBox(height: 8),
        Text(
          'Langkah $step dari $_total',
          style: Theme.of(context).textTheme.bodyMedium
              ?.copyWith(color: AppColors.inkSecondary),
        ),
      ],
    );
  }
}

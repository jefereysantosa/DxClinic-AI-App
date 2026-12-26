import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/views/complaint_page.dart';
import 'package:dxclinic_mobile/views/summary_page.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:material_ui/material_ui.dart';

/// Isi layar hasil saat sistem tidak cukup yakin untuk mengurutkan kemungkinan.
class AbstainView extends StatelessWidget {
  const AbstainView({super.key});

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ColoredBox(
                  color: AppColors.tealPale,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const ExcludeSemantics(
                        child: SizedBox(
                          height: 160,
                          child: CustomPaint(painter: _ForkPainter()),
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Semantics(
                              header: true,
                              child: Text(
                                'Kami belum cukup yakin',
                                style: textTheme.headlineLarge?.copyWith(
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ),
                            const SizedBox(height: 16),
                            Text(
                              'Datanya belum cukup untuk mengurutkan '
                              'kemungkinan, jadi kami tidak menebak.',
                              style: textTheme.bodyLarge,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                MediaQuery.removePadding(
                  context: context,
                  removeBottom: true,
                  child: ActionRow(
                    label: 'Buat catatan saja',
                    color: AppColors.tealSoft,
                    foregroundColor: AppColors.ink,
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => const SummaryPage(),
                      ),
                    ),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(24),
                  child: Text(
                    'Keluhan Anda tetap bisa dibawa ke dokter.',
                    style: textTheme.bodyMedium?.copyWith(
                      color: AppColors.inkSecondary,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        ActionRow(
          label: 'Tambah keterangan',
          color: AppColors.ink,
          foregroundColor: Colors.white,
          onPressed: () => Navigator.of(context).popUntil(
            (route) =>
                route.settings.name == ComplaintPage.routeName || route.isFirst,
          ),
        ),
      ],
    );
  }
}

/// Jalur yang berhenti di tanda tanya, lalu bercabang tiga putus-putus.
class _ForkPainter extends CustomPainter {
  const _ForkPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width * 0.35, size.height / 2);
    final line = Paint()
      ..color = AppColors.teal
      ..style = PaintingStyle.stroke
      ..strokeWidth = 10;
    canvas.drawLine(Offset(0, center.dy), center, line);

    line.strokeWidth = 6;
    for (final offset in [-44.0, 0.0, 44.0]) {
      final branch = Path()
        ..moveTo(center.dx, center.dy)
        ..lineTo(center.dx + 72, center.dy + offset)
        ..lineTo(size.width, center.dy + offset);
      for (final metric in branch.computeMetrics()) {
        for (var start = 0.0; start < metric.length; start += 18) {
          canvas.drawPath(metric.extractPath(start, start + 10), line);
        }
      }
    }

    canvas
      ..drawCircle(center, 26, Paint()..color = AppColors.teal)
      ..drawCircle(center, 19, Paint()..color = Colors.white);
    final mark = TextPainter(
      text: const TextSpan(
        text: '?',
        style: TextStyle(
          color: AppColors.ink,
          fontSize: 24,
          fontWeight: FontWeight.w800,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    mark
      ..paint(canvas, center - mark.size.center(Offset.zero))
      ..dispose();
  }

  @override
  bool shouldRepaint(_ForkPainter oldDelegate) => false;
}

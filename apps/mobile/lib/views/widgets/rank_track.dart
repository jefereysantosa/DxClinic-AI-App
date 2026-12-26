import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:material_ui/material_ui.dart';

/// Peta jalur MRT dari urutan tanpa diagnosis awal (kiri) ke urutan dengan
/// diagnosis awal (kanan). Jalur yang menyilang berarti urutannya berubah.
class RankTrack extends StatelessWidget {
  const RankTrack({required this.reflection, super.key});

  static const _trackHeight = 56.0;
  static const _colors = [
    AppColors.teal,
    AppColors.ink,
    AppColors.trackNeutral,
  ];

  final Reflection reflection;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.titleMedium
        ?.copyWith(fontWeight: FontWeight.w700);
    final labelHeight = MediaQuery.textScalerOf(context).scale(16) * 1.6;
    final blinded = reflection.blinded;
    final anchored = reflection.anchored;
    String describe(List<String> order) =>
        [for (final (index, disease) in order.indexed) '${index + 1} $disease']
            .join(', ');

    return Semantics(
      label:
          'Tanpa diagnosis awal: ${describe(blinded)}. '
          'Dengan diagnosis awal: ${describe(anchored)}.',
      child: ExcludeSemantics(
        child: CustomPaint(
          painter: _TrackPainter(
            ends: [for (final disease in blinded) anchored.indexOf(disease)],
            colors: _colors,
            labelHeight: labelHeight,
            numberStyle: style!,
          ),
          child: Column(
            children: [
              for (final (index, disease) in blinded.indexed) ...[
                SizedBox(
                  height: labelHeight,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 24),
                    child: Row(
                      children: [
                        for (final (name, alignment) in [
                          (disease, Alignment.centerLeft),
                          (anchored[index], Alignment.centerRight),
                        ])
                          Expanded(
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              alignment: alignment,
                              child: Text(name, style: style),
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: _trackHeight),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _TrackPainter extends CustomPainter {
  const _TrackPainter({
    required this.ends,
    required this.colors,
    required this.labelHeight,
    required this.numberStyle,
  });

  /// Posisi akhir tiap jalur, urut menurut posisi awalnya.
  final List<int> ends;
  final List<Color> colors;
  final double labelHeight;
  final TextStyle numberStyle;

  double _y(int row) =>
      row * (labelHeight + RankTrack._trackHeight) + labelHeight + 22;

  @override
  void paint(Canvas canvas, Size size) {
    // Dari bawah ke atas, supaya jalur peringkat pertama melintas paling depan.
    for (var row = ends.length - 1; row >= 0; row--) {
      final path = Path()
        ..moveTo(0, _y(row))
        ..lineTo(size.width * 0.3, _y(row))
        ..lineTo(size.width * 0.7, _y(ends[row]))
        ..lineTo(size.width, _y(ends[row]));
      final line = Paint()..style = PaintingStyle.stroke;
      canvas
        ..drawPath(
          path,
          line
            ..color = Colors.white
            ..strokeWidth = 20,
        )
        ..drawPath(
          path,
          line
            ..color = _color(row)
            ..strokeWidth = 12,
        );
    }
    for (final (row, end) in ends.indexed) {
      _paintStop(canvas, Offset(44, _y(row)), row + 1, _color(row));
      _paintStop(
        canvas,
        Offset(size.width - 44, _y(end)),
        end + 1,
        _color(row),
      );
    }
  }

  Color _color(int row) => colors[row.clamp(0, colors.length - 1)];

  void _paintStop(Canvas canvas, Offset center, int rank, Color color) {
    canvas
      ..drawCircle(center, 18, Paint()..color = color)
      ..drawCircle(center, 13, Paint()..color = Colors.white);
    final number = TextPainter(
      text: TextSpan(text: '$rank', style: numberStyle),
      textDirection: TextDirection.ltr,
    )..layout();
    number
      ..paint(canvas, center - number.size.center(Offset.zero))
      ..dispose();
  }

  @override
  bool shouldRepaint(_TrackPainter oldDelegate) =>
      oldDelegate.ends != ends || oldDelegate.labelHeight != labelHeight;
}

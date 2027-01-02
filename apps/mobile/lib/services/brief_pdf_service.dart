import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/grounded_report.dart';
import 'package:dxclinic_mobile/models/second_opinion_brief.dart';
import 'package:flutter/services.dart';
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:printing/printing.dart';

class BriefPdfService {
  /// Membuka layar cetak bawaan HP, tempat pengguna memilih simpan sebagai PDF.
  Future<void> save(SecondOpinionBrief brief) => Printing.layoutPdf(
    name: 'ringkasan-dxclinic.pdf',
    onLayout: (format) => build(brief, format),
  );

  Future<Uint8List> build(
    SecondOpinionBrief brief,
    PdfPageFormat format,
  ) async {
    final teal = PdfColor.fromInt(AppColors.teal.toARGB32());
    // Font bawaan PDF tidak punya tanda kutip miring dari papan ketik HP.
    final document = pw.Document(
      title: 'Ringkasan DxClinic',
      theme: pw.ThemeData.withFont(
        base: await _font('Regular'),
        bold: await _font('Bold'),
      ),
    );
    final bold = pw.TextStyle(fontWeight: pw.FontWeight.bold, color: teal);
    const small = pw.TextStyle(fontSize: 10);

    List<pw.Widget> section(BriefSection section) => [
      pw.Text(section.title, style: bold),
      pw.SizedBox(height: 4),
      for (final line in section.lines)
        pw.Text(line, overflow: pw.TextOverflow.span),
      pw.SizedBox(height: 16),
    ];

    document.addPage(
      pw.MultiPage(
        pageFormat: format,
        margin: const pw.EdgeInsets.all(48),
        build: (_) => [
          pw.Text('Ringkasan untuk dokter', style: bold.copyWith(fontSize: 22)),
          pw.SizedBox(height: 4),
          pw.Text(brief.patient, style: const pw.TextStyle(fontSize: 13)),
          pw.Divider(color: teal, height: 24),
          for (final item in brief.sections) ...section(item),
          if (brief.report case final report?) ...[
            pw.Divider(color: teal, height: 24),
            pw.Text(GroundedReport.title, style: bold.copyWith(fontSize: 18)),
            pw.SizedBox(height: 4),
            pw.Text(GroundedReport.subtitle),
            pw.SizedBox(height: 16),
            for (final item in report.sections) ...section(item),
            if (report.sources.isNotEmpty)
              ...section((
                title: GroundedReport.sourcesTitle,
                lines: [
                  for (final source in report.sources)
                    '[${source.number}] ${source.id}: "${source.excerpt}"',
                ],
              )),
            pw.Text(report.note, style: small),
            pw.SizedBox(height: 8),
          ],
          pw.Text(brief.footer, style: small),
        ],
      ),
    );
    return document.save();
  }

  Future<pw.Font> _font(String weight) async =>
      pw.Font.ttf(await rootBundle.load('assets/fonts/Roboto-$weight.ttf'));
}

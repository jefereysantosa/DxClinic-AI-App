import 'package:dxclinic_mobile/app/app_theme.dart';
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

    document.addPage(
      pw.MultiPage(
        pageFormat: format,
        margin: const pw.EdgeInsets.all(48),
        build: (_) => [
          pw.Text('Ringkasan untuk dokter', style: bold.copyWith(fontSize: 22)),
          pw.SizedBox(height: 4),
          pw.Text(brief.patient, style: const pw.TextStyle(fontSize: 13)),
          pw.Divider(color: teal, height: 24),
          for (final section in brief.sections) ...[
            pw.Text(section.title, style: bold),
            pw.SizedBox(height: 4),
            for (final line in section.lines)
              pw.Text(line, overflow: pw.TextOverflow.span),
            pw.SizedBox(height: 16),
          ],
          pw.Text(brief.footer, style: const pw.TextStyle(fontSize: 10)),
        ],
      ),
    );
    return document.save();
  }

  Future<pw.Font> _font(String weight) async =>
      pw.Font.ttf(await rootBundle.load('assets/fonts/Roboto-$weight.ttf'));
}

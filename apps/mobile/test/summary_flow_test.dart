import 'dart:convert';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/second_opinion_brief.dart';
import 'package:dxclinic_mobile/services/brief_pdf_service.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/summary_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:pdf/pdf.dart';

class _FakePdfService extends BriefPdfService {
  SecondOpinionBrief? saved;
  bool fails = false;

  @override
  Future<void> save(SecondOpinionBrief brief) async {
    if (fails) throw Exception('printer');
    saved = brief;
  }
}

void main() {
  Map<String, Object?> brief({
    String status = 'done',
    String? diagnosis = 'Bronkitis',
    String? medications,
    Map<String, Object?>? report,
  }) => {
    'grounded_report_status': report == null ? 'not_configured' : 'ready',
    'grounded_report': report,
    'status': status,
    'intake': {
      'age': 45,
      'sex': 'male',
      'story': 'Batuk tiga minggu',
      'medications': medications,
      'initial_diagnosis': diagnosis,
      'initial_diagnosis_when': diagnosis == null ? null : '2 minggu lalu',
      'red_flags': <String>[],
    },
    'findings': [
      {
        'feature_code': 'E_201',
        'label': 'Batuk',
        'value': 'yes',
        'duration': '3 minggu',
      },
      {'feature_code': 'E_89', 'label': 'Mudah lelah', 'value': 'yes'},
      {'feature_code': 'E_91', 'label': 'Demam', 'value': 'no'},
    ],
    'answers': [
      {'text': 'Apakah Anda merokok?', 'answer': 'unknown'},
    ],
    'analysis': {
      'differentials': [
        if (status == 'done')
          for (final disease in ['Tuberkulosis', 'Bronkitis'])
            {
              'disease': disease,
              'score': 0.4,
              'evidence_for': <String>[],
              'evidence_against': <String>[],
            },
      ],
      'reflection': status != 'done' || diagnosis == null
          ? null
          : [
              {'disease': 'Tuberkulosis', 'blinded': 0.46, 'anchored': 0.35},
              {'disease': 'Bronkitis', 'blinded': 0.31, 'anchored': 0.47},
            ],
      'provenance': {'model_version': 'sample'},
    },
  };

  Map<String, Object?> report({
    String excerpt = 'Batuk lebih dari dua pekan.',
  }) {
    Map<String, Object?> cite(int chunk) => {
      'source_id': 'panduan-batuk',
      'chunk_id': 'panduan-batuk:chunk-000$chunk',
      'excerpt': chunk == 1 ? excerpt : 'Catat lama keluhan.',
    };
    return {
      'schema_version': '1.0',
      'sections': [
        {
          'kind': 'evidence_explanation',
          'content': 'Lama batuk perlu dicatat.',
          'citations': [cite(1), cite(2)],
        },
        {
          'kind': 'discussion_points',
          'content': 'Tanyakan pemeriksaan dahak.',
          'citations': [cite(2)],
        },
        {
          'kind': 'uncertainty',
          'content': 'Hasil rontgen belum ada.',
          'citations': <Object>[],
        },
      ],
      'provenance': {
        'model_version': 'qwen-test',
        'prompt_version': 'grounded-report-v1',
        'corpus_version': 'corpus-v1',
        'corpus_sha256': 'a' * 64,
        'calibration_version': null,
        'provider_request_id': null,
      },
      'disclaimer': 'Bukan diagnosis final.',
    };
  }

  Future<void> openSummary(
    WidgetTester tester,
    MockClientHandler handler, {
    BriefPdfService? pdfService,
  }) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.light,
        home: SummaryPage(
          service: CaseService(client: MockClient(handler)),
          clinicCase: const ClinicCase(id: 'abc', status: 'done'),
          pdfService: pdfService,
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  MockClientHandler respond(Map<String, Object?> body) =>
      (_) async => http.Response(jsonEncode(body), 200);

  testWidgets('ringkasan berisi keluhan, hasil, dan pertanyaan', (
    tester,
  ) async {
    final pdf = _FakePdfService();
    await openSummary(
      tester,
      respond(brief(medications: 'Obat batuk dari apotek')),
      pdfService: pdf,
    );

    for (final text in [
      'Laki-laki, 45 tahun',
      'Batuk 3 minggu, mudah lelah.',
      'Tidak ada: demam.',
      'Apakah Anda merokok? Tidak tahu.',
      'Obat batuk dari apotek',
      'Bronkitis, 2 minggu lalu',
      'Tuberkulosis, Bronkitis.',
      'Urutannya berubah karena diagnosis awal.',
      'Apakah Tuberkulosis perlu diperiksa?',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
    expect(find.text('Riwayat penyakit'), findsNothing);

    await tester.tap(find.text('Simpan ringkasan'));
    await tester.pumpAndSettle();
    expect(pdf.saved, isNotNull);
  });

  testWidgets('laporan AI tampil dengan nomor dan kutipan sumber', (
    tester,
  ) async {
    await openSummary(tester, respond(brief(report: report())));

    for (final text in [
      'Penjelasan AI',
      'Penjelasan dari sumber',
      'Lama batuk perlu dicatat. [1] [2]',
      'Tanyakan pemeriksaan dahak. [2]',
      'Hasil rontgen belum ada.',
      '[1] panduan-batuk',
      '[2] panduan-batuk',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
    expect(find.textContaining('Bukan diagnosis final.'), findsOneWidget);
    expect(find.textContaining('qwen-test'), findsOneWidget);

    expect(find.textContaining('dua pekan'), findsNothing);
    await tester.ensureVisible(find.text('[1] panduan-batuk'));
    await tester.tap(find.text('[1] panduan-batuk'));
    await tester.pumpAndSettle();
    expect(find.text('"Batuk lebih dari dua pekan."'), findsOneWidget);
  });

  testWidgets('tanpa laporan AI bagiannya tidak muncul', (tester) async {
    await openSummary(tester, respond(brief()));

    expect(find.text('Penjelasan AI'), findsNothing);
    expect(find.text('Sumber yang dikutip'), findsNothing);
  });

  testWidgets('tanpa diagnosis awal tidak menyebut urutan berubah', (
    tester,
  ) async {
    await openSummary(tester, respond(brief(diagnosis: null)));

    expect(find.text('Belum ada'), findsOneWidget);
    expect(find.textContaining('Urutannya'), findsNothing);
  });

  testWidgets('saat sistem ragu tetap ada catatan tanpa nama penyakit', (
    tester,
  ) async {
    await openSummary(tester, respond(brief(status: 'abstained')));

    expect(find.textContaining('Data belum cukup'), findsOneWidget);
    expect(find.text('Pemeriksaan apa yang saya perlukan?'), findsOneWidget);
    expect(find.textContaining('Tuberkulosis'), findsNothing);
    expect(find.text('Simpan catatan'), findsOneWidget);
  });

  testWidgets('gagal memuat atau menyimpan bisa dicoba lagi', (tester) async {
    var fails = true;
    final pdf = _FakePdfService()..fails = true;
    await openSummary(
      tester,
      (_) async => fails
          ? http.Response('', 500)
          : http.Response(jsonEncode(brief()), 200),
      pdfService: pdf,
    );
    expect(find.textContaining('Ringkasan belum bisa dimuat'), findsOneWidget);

    fails = false;
    await tester.tap(find.text('Coba lagi'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Simpan ringkasan'));
    await tester.pumpAndSettle();
    expect(find.text('PDF belum bisa dibuat. Coba lagi.'), findsOneWidget);

    pdf.fails = false;
    await tester.tap(find.text('Simpan ringkasan'));
    await tester.pumpAndSettle();
    expect(find.text('PDF belum bisa dibuat. Coba lagi.'), findsNothing);
    expect(pdf.saved, isNotNull);
  });

  testWidgets('layar kecil dengan teks besar tidak terpotong', (tester) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await openSummary(tester, respond(brief(report: report())));
    expect(find.text('Simpan ringkasan'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('PDF jadi walau isian panjang dan memakai tanda kutip miring', (
    tester,
  ) async {
    final data = brief(
      diagnosis: 'Kata dokter \u201cbronkitis\u201d\u2026',
      medications: 'Obat batuk dari apotek. ' * 400,
      report: report(excerpt: 'Batuk lebih dari dua pekan. ' * 170),
    );
    final bytes = await tester.runAsync(
      () => BriefPdfService().build(
        SecondOpinionBrief.fromJson(data),
        PdfPageFormat.a4,
      ),
    );

    expect(latin1.decode(bytes!.sublist(0, 5)), '%PDF-');
  });
}

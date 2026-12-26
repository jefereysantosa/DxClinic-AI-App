import 'dart:convert';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/complaint_page.dart';
import 'package:dxclinic_mobile/views/result_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  Map<String, Object?> result({
    List<double>? anchored,
    String status = 'done',
  }) {
    const scores = {'Tuberkulosis': 0.46, 'Bronkitis': 0.31, 'Pneumonia': 0.12};
    return {
      'status': status,
      'differentials': [
        if (status == 'done')
          for (final MapEntry(key: disease, value: score) in scores.entries)
            {
              'disease': disease,
              'score': score,
              'evidence_for': ['Batuk 3 minggu', 'Berat badan turun'],
              'evidence_against': ['Tidak demam'],
            },
      ],
      'reflection': anchored == null
          ? null
          : [
              for (final (index, disease) in scores.keys.indexed)
                {
                  'disease': disease,
                  'blinded': scores[disease],
                  'anchored': anchored[index],
                },
            ],
    };
  }

  Future<void> openResult(
    WidgetTester tester,
    MockClientHandler handler,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.light,
        home: ResultPage(
          service: CaseService(client: MockClient(handler)),
          clinicCase: const ClinicCase(id: 'abc', status: 'analysis'),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  MockClientHandler respond(Map<String, Object?> body) =>
      (_) async => http.Response(jsonEncode(body), 201);

  Future<void> tap(WidgetTester tester, String text) async {
    await tester.ensureVisible(find.text(text));
    await tester.pumpAndSettle();
    await tester.tap(find.text(text));
    await tester.pumpAndSettle();
  }

  testWidgets('hasil lalu perbandingan saat urutan berubah', (tester) async {
    await openResult(tester, respond(result(anchored: [0.35, 0.47, 0.09])));

    expect(find.text('3 kemungkinan untuk ditanyakan'), findsOneWidget);
    expect(find.text('Skor 46'), findsOneWidget);
    expect(find.textContaining('Lainnya: skor 11.'), findsOneWidget);

    await tap(tester, 'Bandingkan');
    expect(find.text('Urutannya berubah'), findsOneWidget);
    expect(
      find.bySemanticsLabel(
        'Tanpa diagnosis awal: 1 Tuberkulosis, 2 Bronkitis, 3 Pneumonia. '
        'Dengan diagnosis awal: 1 Bronkitis, 2 Tuberkulosis, 3 Pneumonia.',
      ),
      findsOneWidget,
    );

    await tap(tester, 'Buat ringkasan');
    expect(find.text('Ringkasan'), findsOneWidget);
  });

  testWidgets('urutan tetap tidak disebut berubah', (tester) async {
    await openResult(tester, respond(result(anchored: [0.46, 0.31, 0.12])));

    await tap(tester, 'Bandingkan');
    expect(find.text('Urutannya tetap'), findsOneWidget);
  });

  testWidgets('tanpa diagnosis awal langsung ke ringkasan', (tester) async {
    await openResult(tester, respond(result()));

    expect(find.text('Bandingkan'), findsNothing);
    await tap(tester, 'Buat ringkasan');
    expect(find.text('Ringkasan'), findsOneWidget);
  });

  testWidgets('hasil gagal dimuat bisa dicoba lagi', (tester) async {
    var fails = true;
    await openResult(
      tester,
      (_) async => fails
          ? http.Response('', 500)
          : http.Response(jsonEncode(result()), 201),
    );
    expect(find.textContaining('Hasil belum bisa dimuat'), findsOneWidget);

    fails = false;
    await tap(tester, 'Coba lagi');
    expect(find.text('Ini bukan diagnosis'), findsOneWidget);
  });

  testWidgets('sistem ragu mengembalikan pengguna ke keluhan', (tester) async {
    final service = CaseService(
      client: MockClient(respond(result(status: 'abstained'))),
    );
    const clinicCase = ClinicCase(id: 'abc', status: 'analysis');
    final navigator = GlobalKey<NavigatorState>();
    await tester.pumpWidget(
      MaterialApp(
        navigatorKey: navigator,
        theme: AppTheme.light,
        home: const Text('Awal'),
      ),
    );
    navigator.currentState!
      ..push(
        MaterialPageRoute<void>(
          settings: const RouteSettings(name: ComplaintPage.routeName),
          builder: (_) =>
              ComplaintPage(clinicCase: clinicCase, service: service),
        ),
      )
      ..push(
        MaterialPageRoute<void>(
          builder: (_) => ResultPage(service: service, clinicCase: clinicCase),
        ),
      );
    await tester.pumpAndSettle();
    expect(find.text('Kami belum cukup yakin'), findsOneWidget);

    await tap(tester, 'Tambah keterangan');
    expect(find.text('Apa yang Anda rasakan?'), findsOneWidget);
  });

  testWidgets('layar kecil dengan teks besar tidak terpotong', (tester) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await openResult(tester, respond(result(anchored: [0.35, 0.47, 0.09])));
    await tap(tester, 'Bandingkan');
    expect(find.text('Urutannya berubah'), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tester.pumpWidget(const SizedBox());
    await openResult(tester, respond(result(status: 'abstained')));
    expect(find.text('Kami belum cukup yakin'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

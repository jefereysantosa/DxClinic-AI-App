import 'dart:convert';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/findings_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  const findings = [
    Finding(
      featureCode: 'E_201',
      label: 'Batuk',
      isPresent: true,
      duration: '3 minggu',
    ),
    Finding(featureCode: 'E_91', label: 'Demam', isPresent: false),
  ];

  Future<void> openFindings(WidgetTester tester, MockClientHandler handler) =>
      tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.light,
          home: FindingsPage(
            service: CaseService(client: MockClient(handler)),
            clinicCase: const ClinicCase(id: 'abc', status: 'review'),
            findings: findings,
          ),
        ),
      );

  Future<void> tap(WidgetTester tester, String text) async {
    await tester.ensureVisible(find.text(text).last);
    await tester.pumpAndSettle();
    await tester.tap(find.text(text).last);
    await tester.pumpAndSettle();
  }

  testWidgets('gejala bisa diperbaiki lalu dikirim', (tester) async {
    late http.Request sent;
    await openFindings(tester, (request) async {
      if (request.method == 'PUT') sent = request;
      return http.Response('{"question":null}', 200);
    });

    await tap(tester, 'Batuk');
    await tap(tester, 'Tidak');
    await tap(tester, 'Simpan');
    expect(find.text('3 minggu'), findsNothing);

    await tap(tester, 'Demam');
    await tap(tester, 'Ada');
    await tester.enterText(find.byType(TextFormField), ' 2 hari ');
    await tap(tester, 'Simpan');
    expect(find.text('2 hari'), findsOneWidget);

    await tap(tester, 'Sudah benar');
    expect(sent.method, 'PUT');
    expect(sent.url.path, '/api/v1/cases/abc/extraction');
    expect(jsonDecode(sent.body), {
      'findings': [
        {
          'feature_code': 'E_201',
          'label': 'Batuk',
          'value': 'no',
          'duration': null,
        },
        {
          'feature_code': 'E_91',
          'label': 'Demam',
          'value': 'yes',
          'duration': '2 hari',
        },
      ],
    });
    expect(find.text('Hasil telaah'), findsOneWidget);
  });

  testWidgets('menutup lembar tanpa Simpan tidak mengubah gejala', (
    tester,
  ) async {
    await openFindings(tester, (_) async => http.Response('{}', 200));

    await tap(tester, 'Batuk');
    await tap(tester, 'Tidak');
    await tester.tapAt(const Offset(20, 20));
    await tester.pumpAndSettle();

    expect(find.text('Simpan'), findsNothing);
    expect(find.text('3 minggu'), findsOneWidget);
  });

  testWidgets('gagal simpan pada layar kecil dengan teks besar', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await openFindings(tester, (_) async => http.Response('{}', 500));

    await tap(tester, 'Batuk');
    await tap(tester, 'Simpan');
    await tap(tester, 'Sudah benar');

    expect(find.textContaining('Belum tersimpan'), findsOneWidget);
    expect(find.text('3 minggu'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

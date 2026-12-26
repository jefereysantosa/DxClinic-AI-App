import 'dart:convert';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/complaint_page.dart';
import 'package:dxclinic_mobile/views/widgets/labeled_field.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  Finder field(String label) => find.descendant(
    of: find.widgetWithText(LabeledField, label),
    matching: find.byType(TextFormField),
  );

  Future<void> next(WidgetTester tester) async {
    await tester.tap(find.text('Lanjut'));
    await tester.pumpAndSettle();
  }

  Future<void> openComplaint(WidgetTester tester, MockClientHandler handler) =>
      tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.light,
          home: ComplaintPage(
            clinicCase: const ClinicCase(id: 'abc', status: 'intake'),
            service: CaseService(client: MockClient(handler)),
          ),
        ),
      );

  Future<void> fillComplaint(WidgetTester tester) async {
    await tester.enterText(
      field('Ceritakan dengan bahasa sendiri'),
      'Batuk tiga minggu',
    );
    await tester.enterText(field('Usia'), '45');
    await tester.ensureVisible(find.text('Jenis kelamin'));
    await tester.tap(
      find.descendant(
        of: find.widgetWithText(LabeledField, 'Jenis kelamin'),
        matching: find.byIcon(Icons.arrow_drop_down),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Laki-laki').last);
    await tester.pumpAndSettle();
  }

  testWidgets('keluhan wajib diisi sebelum lanjut', (tester) async {
    await openComplaint(tester, (_) async => http.Response('{}', 200));

    await next(tester);

    expect(find.text('Ceritakan dulu apa yang Anda rasakan.'), findsOneWidget);
    expect(find.text('Isi usia 0 sampai 120.'), findsOneWidget);
    expect(find.text('Pilih jenis kelamin.'), findsOneWidget);
    expect(find.text('Langkah 1 dari 6'), findsOneWidget);
  });

  testWidgets('isian tiga langkah terkirim dan tetap ada saat kembali', (
    tester,
  ) async {
    final bodies = <Map<String, dynamic>>[];
    await openComplaint(tester, (request) async {
      bodies.add(jsonDecode(request.body) as Map<String, dynamic>);
      return http.Response('{}', 200);
    });

    await fillComplaint(tester);
    await next(tester);
    await tester.enterText(field('Obat yang sedang diminum'), 'Obat batuk');
    await tester.tap(find.text('Tambah hasil pemeriksaan'));
    await tester.pumpAndSettle();
    // Ketikan harus masuk ke isian baru, bukan isian obat yang tadi aktif.
    tester.testTextInput.enterText('Rontgen normal');
    await tester.pump();
    await next(tester);

    await next(tester);
    expect(find.textContaining('Isi diagnosisnya'), findsOneWidget);
    expect(bodies, isEmpty);

    await tester.enterText(field('Diagnosis dari dokter'), 'Bronkitis');
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Rontgen normal'), findsOneWidget);
    await next(tester);
    expect(find.text('Bronkitis'), findsOneWidget);

    await next(tester);
    expect(find.text('Tanda bahaya'), findsOneWidget);
    expect(bodies.single, {
      'age': 45,
      'sex': 'male',
      'story': 'Batuk tiga minggu',
      'medical_history': null,
      'medications': 'Obat batuk',
      'exam_results': 'Rontgen normal',
      'initial_diagnosis': 'Bronkitis',
      'initial_diagnosis_when': null,
    });
  });

  testWidgets('tanpa diagnosis bisa lanjut, dan gagal simpan bisa diulang', (
    tester,
  ) async {
    var status = 500;
    await openComplaint(tester, (_) async => http.Response('{}', status));
    await fillComplaint(tester);
    await next(tester);
    await next(tester);

    await tester.ensureVisible(find.text('Belum ada diagnosis'));
    await tester.tap(find.text('Belum ada diagnosis'));
    await tester.pumpAndSettle();
    expect(find.textContaining('tetap ditelaah'), findsOneWidget);

    await next(tester);
    expect(find.textContaining('Belum tersimpan'), findsOneWidget);

    status = 200;
    await next(tester);
    expect(find.text('Tanda bahaya'), findsOneWidget);
  });

  testWidgets('layar kecil dengan teks besar tidak terpotong', (tester) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await openComplaint(tester, (_) async => http.Response('{}', 200));

    await next(tester);
    await fillComplaint(tester);
    await next(tester);
    await next(tester);

    expect(find.text('Diagnosis awal'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

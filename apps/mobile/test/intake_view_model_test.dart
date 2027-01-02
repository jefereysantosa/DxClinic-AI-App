import 'dart:async';
import 'dart:convert';

import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/intake_view_model.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  IntakeViewModel filled(MockClientHandler handler) =>
      IntakeViewModel(
          CaseService(client: MockClient(handler)),
          const ClinicCase(id: 'abc', status: 'intake'),
        )
        ..story = ' Batuk tiga minggu '
        ..age = '45'
        ..sex = Sex.male
        ..medications = '  '
        ..diagnosis = 'Bronkitis'
        ..diagnosisWhen = '2 minggu lalu'
        ..setNoRedFlags(true);

  test('isian kosong dikirim sebagai null', () async {
    late http.Request sent;
    final viewModel = filled((request) async {
      sent = request;
      return http.Response('{"findings":[]}', 200);
    });

    expect(await viewModel.submit(), isEmpty);
    expect(sent.method, 'PATCH');
    expect(sent.url.path, '/api/v1/cases/abc/intake');
    expect(jsonDecode(sent.body), {
      'age': 45,
      'sex': 'male',
      'story': 'Batuk tiga minggu',
      'medical_history': null,
      'medications': null,
      'exam_results': null,
      'initial_diagnosis': 'Bronkitis',
      'initial_diagnosis_when': '2 minggu lalu',
      'red_flags': <String>[],
    });
  });

  test('diagnosis tidak dikirim bila belum ada diagnosis', () async {
    late Map<String, dynamic> body;
    final viewModel = filled((request) async {
      body = jsonDecode(request.body) as Map<String, dynamic>;
      return http.Response('{"findings":[]}', 200);
    })..setNoDiagnosis(true);

    expect(await viewModel.submit(), isEmpty);
    expect(body['initial_diagnosis'], isNull);
    expect(body['initial_diagnosis_when'], isNull);
  });

  test('kasus yang hilang di server punya pesan sendiri', () async {
    final viewModel = filled((_) async => http.Response('{}', 404));

    expect(await viewModel.submit(), isNull);
    expect(viewModel.errorMessage, contains('Keluhan baru'));
    expect(viewModel.isLoading, isFalse);
  });

  for (final status in [502, 503]) {
    test('AI yang gagal ($status) tidak disebut masalah koneksi', () async {
      final viewModel = filled((_) async => http.Response('{}', status));

      expect(await viewModel.submit(), isNull);
      expect(viewModel.errorMessage, contains('Layanan AI'));
      expect(viewModel.errorMessage, isNot(contains('Periksa koneksi')));
    });
  }

  testWidgets('AI yang menjawab setelah satu menit tetap ditunggu', (
    tester,
  ) async {
    final viewModel = filled((_) async {
      await Future<void>.delayed(const Duration(seconds: 65));
      return http.Response('{"findings":[]}', 200);
    });

    final submitted = viewModel.submit();
    await tester.pump(const Duration(seconds: 65));
    expect(await submitted, isEmpty);
    expect(viewModel.errorMessage, isNull);
  });

  testWidgets('AI yang tidak pernah menjawab akhirnya berhenti ditunggu', (
    tester,
  ) async {
    final viewModel = filled((_) => Completer<http.Response>().future);

    final submitted = viewModel.submit();
    await tester.pump(const Duration(minutes: 2));
    expect(await submitted, isNull);
    expect(viewModel.errorMessage, isNotNull);
    expect(viewModel.isLoading, isFalse);
  });

  test('tanda bahaya dan "Tidak ada" tidak bisa dipilih bersamaan', () {
    final viewModel = filled((_) async => http.Response('{"findings":[]}', 200))
      ..setNoRedFlags(false);
    expect(viewModel.validateRedFlags(), isNotNull);

    viewModel
      ..setNoRedFlags(true)
      ..setRedFlag(RedFlag.severeBreathlessness, selected: true);
    expect(viewModel.noRedFlags, isFalse);
    expect(viewModel.isEmergency, isTrue);

    viewModel.setNoRedFlags(true);
    expect(viewModel.isEmergency, isFalse);
    expect(viewModel.validateRedFlags(), isNull);
  });

  test('usia di luar batas ditolak', () {
    final viewModel = filled(
      (_) async => http.Response('{"findings":[]}', 200),
    );

    expect(viewModel.validateAge('0'), isNull);
    expect(viewModel.validateAge('120'), isNull);
    expect(viewModel.validateAge('121'), isNotNull);
    expect(viewModel.validateAge(''), isNotNull);
  });
}

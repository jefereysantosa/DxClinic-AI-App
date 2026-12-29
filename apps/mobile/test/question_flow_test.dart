import 'dart:async';
import 'dart:convert';

import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/question.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/question_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  Future<void> openQuestion(
    WidgetTester tester,
    MockClientHandler handler, {
    bool isRedFlag = false,
  }) => tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light,
      home: QuestionPage(
        service: CaseService(client: MockClient(handler)),
        clinicCase: const ClinicCase(id: 'abc', status: 'question'),
        question: Question(
          id: 'q1',
          orderNo: 1,
          text: 'Apakah Anda berkeringat?',
          isRedFlag: isRedFlag,
        ),
      ),
    ),
  );

  Future<void> tap(WidgetTester tester, String text) async {
    await tester.ensureVisible(find.text(text));
    await tester.pumpAndSettle();
    await tester.tap(find.text(text));
    await tester.pumpAndSettle();
  }

  testWidgets('pertanyaan berjalan satu per satu sampai hasil', (tester) async {
    final answers = <String, String>{};
    await openQuestion(tester, (request) async {
      final path = request.url.pathSegments;
      if (path.last == 'answer') {
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        answers[path[path.length - 2]] = body['answer'] as String;
        return http.Response('{}', 200);
      }
      return http.Response(
        answers.length == 1
            ? '{"question":{"question_id":"q2","order_no":2,'
                  '"text":"Apakah Anda merokok?"}}'
            : '{"question":null}',
        200,
      );
    });

    await tap(tester, 'Lanjut');
    expect(find.text('Pilih satu jawaban.'), findsOneWidget);
    expect(answers, isEmpty);

    await tap(tester, 'Ya');
    expect(find.text('Pilih satu jawaban.'), findsNothing);
    await tap(tester, 'Lanjut');
    expect(find.text('Pertanyaan 2'), findsOneWidget);
    expect(find.text('Apakah Anda merokok?'), findsOneWidget);
    expect(find.byIcon(Icons.check_circle), findsNothing);

    await tap(tester, 'Tidak tahu');
    await tap(tester, 'Lanjut');
    expect(answers, {'q1': 'yes', 'q2': 'unknown'});
    expect(find.text('Hasil telaah'), findsOneWidget);
  });

  testWidgets('jawaban tetap terpilih saat gagal simpan di layar kecil', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await openQuestion(tester, (_) async => http.Response('{}', 500));

    await tap(tester, 'Tidak');
    await tap(tester, 'Lanjut');

    expect(find.textContaining('Belum tersimpan'), findsOneWidget);
    expect(find.byIcon(Icons.check_circle), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('jawaban tanda bahaya langsung ke IGD dan bisa diperbaiki', (
    tester,
  ) async {
    final answers = <String>[];
    final server = Completer<void>();
    await openQuestion(tester, isRedFlag: true, (request) async {
      if (request.url.pathSegments.last != 'answer') {
        return http.Response('{"question":null}', 200);
      }
      final body = jsonDecode(request.body) as Map<String, dynamic>;
      answers.add(body['answer'] as String);
      await server.future;
      return http.Response('{}', 200);
    });

    await tap(tester, 'Ya');
    await tester.tap(find.text('Lanjut'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Pergi sekarang'), findsOneWidget);
    expect(answers, ['yes']);

    server.complete();
    await tap(tester, 'Salah pilih? Kembali');
    expect(find.text('Apakah Anda berkeringat?'), findsOneWidget);

    await tap(tester, 'Tidak');
    await tap(tester, 'Lanjut');
    expect(answers, ['yes', 'no']);
    expect(find.text('Hasil telaah'), findsOneWidget);
  });
}

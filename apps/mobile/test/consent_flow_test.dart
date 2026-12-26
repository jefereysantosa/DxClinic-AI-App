import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/views/consent_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  Future<void> openConsent(WidgetTester tester, MockClientHandler handler) =>
      tester.pumpWidget(
        MaterialApp(
          home: ConsentPage(service: CaseService(client: MockClient(handler))),
        ),
      );

  testWidgets('kasus baru dibuat setelah pengguna setuju', (tester) async {
    var requests = 0;
    await openConsent(tester, (request) async {
      requests++;
      expect(request.url.path, '/api/v1/cases');
      expect(request.body, '{"consent":true}');
      return http.Response('{"case_id":"abc","status":"intake"}', 201);
    });

    await tester.tap(find.text('Lanjut'));
    await tester.pumpAndSettle();
    expect(requests, 0);

    await tester.tap(find.text('Saya mengerti dan setuju'));
    await tester.pump();
    await tester.tap(find.text('Lanjut'));
    await tester.pumpAndSettle();
    expect(requests, 1);
    expect(find.text('Keluhan'), findsOneWidget);
  });

  testWidgets('pesan muncul dan bisa dicoba lagi saat server gagal', (
    tester,
  ) async {
    await openConsent(tester, (_) async => http.Response('', 500));

    await tester.tap(find.text('Saya mengerti dan setuju'));
    await tester.pump();
    await tester.tap(find.text('Lanjut'));
    await tester.pumpAndSettle();

    expect(find.textContaining('Belum bisa terhubung'), findsOneWidget);
    expect(find.text('Sebelum mulai'), findsOneWidget);
  });
}

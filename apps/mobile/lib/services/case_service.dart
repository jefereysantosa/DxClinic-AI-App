import 'dart:convert';

import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/api_config.dart';
import 'package:http/http.dart' as http;

class CaseService {
  CaseService({http.Client? client}) : _client = client ?? http.Client();

  final http.Client _client;

  Future<ClinicCase> createCase() async {
    final response = await _client
        .post(
          Uri.parse('${ApiConfig.baseUrl}/cases'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'consent': true}),
        )
        .timeout(const Duration(seconds: 15));
    if (response.statusCode != 201) {
      throw http.ClientException('HTTP ${response.statusCode}');
    }
    return ClinicCase.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }
}

import 'dart:convert';

import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/api_config.dart';
import 'package:http/http.dart' as http;

class CaseNotFoundException implements Exception {}

class CaseService {
  CaseService({http.Client? client}) : _client = client ?? http.Client();

  static const _headers = {'Content-Type': 'application/json'};
  static const _timeout = Duration(seconds: 15);

  final http.Client _client;

  Future<ClinicCase> createCase() async {
    final response = await _client
        .post(
          Uri.parse('${ApiConfig.baseUrl}/cases'),
          headers: _headers,
          body: jsonEncode({'consent': true}),
        )
        .timeout(_timeout);
    if (response.statusCode != 201) {
      throw http.ClientException('HTTP ${response.statusCode}');
    }
    return ClinicCase.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }

  Future<void> saveIntake(String caseId, CaseIntake intake) async {
    final response = await _client
        .patch(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/intake'),
          headers: _headers,
          body: jsonEncode(intake.toJson()),
        )
        .timeout(_timeout);
    if (response.statusCode == 404) throw CaseNotFoundException();
    if (response.statusCode != 200) {
      throw http.ClientException('HTTP ${response.statusCode}');
    }
  }
}

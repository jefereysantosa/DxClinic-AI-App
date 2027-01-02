import 'dart:convert';

import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/models/question.dart';
import 'package:dxclinic_mobile/models/second_opinion_brief.dart';
import 'package:dxclinic_mobile/services/api_config.dart';
import 'package:http/http.dart' as http;

class CaseNotFoundException implements Exception {}

/// Server terhubung, tetapi model atau LLM-nya gagal (502 dan 503).
class AiUnavailableException implements Exception {}

class CaseService {
  CaseService({http.Client? client}) : _client = client ?? http.Client();

  static const _headers = {'Content-Type': 'application/json'};
  static const _timeout = Duration(seconds: 15);

  /// Backend menunggu LLM sampai 60 detik per percobaan, lalu mengulang.
  static const _llmTimeout = Duration(minutes: 2);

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

  Future<List<Finding>> saveIntake(String caseId, CaseIntake intake) async {
    final response = await _client
        .patch(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/intake'),
          headers: _headers,
          body: jsonEncode(intake.toJson()),
        )
        .timeout(_llmTimeout);
    _checkSaved(response);
    final body = jsonDecode(response.body) as Map<String, dynamic>;
    return [
      for (final item in body['findings'] as List<dynamic>)
        Finding.fromJson(item as Map<String, dynamic>),
    ];
  }

  Future<void> confirmFindings(String caseId, List<Finding> findings) async {
    final response = await _client
        .put(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/extraction'),
          headers: _headers,
          body: jsonEncode({
            'findings': [for (final finding in findings) finding.toJson()],
          }),
        )
        .timeout(_timeout);
    _checkSaved(response);
  }

  /// Mengembalikan null bila pertanyaan sudah cukup.
  Future<Question?> nextQuestion(String caseId) async {
    final response = await _client
        .post(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/questions/next'),
          headers: _headers,
        )
        .timeout(_timeout);
    _checkSaved(response);
    final body = jsonDecode(response.body) as Map<String, dynamic>;
    final question = body['question'] as Map<String, dynamic>?;
    return question == null ? null : Question.fromJson(question);
  }

  Future<void> answerQuestion(
    String caseId,
    String questionId,
    Answer answer,
  ) async {
    final response = await _client
        .post(
          Uri.parse(
            '${ApiConfig.baseUrl}/cases/$caseId/questions/$questionId/answer',
          ),
          headers: _headers,
          body: jsonEncode({'answer': answer.name}),
        )
        .timeout(_timeout);
    _checkSaved(response);
  }

  Future<AnalysisResult> runAnalysis(String caseId) async {
    final response = await _client
        .post(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/analysis-runs'),
          headers: _headers,
        )
        .timeout(_timeout);
    _checkSaved(response, expected: 201);
    return AnalysisResult.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }

  Future<SecondOpinionBrief> getBrief(String caseId) async {
    final response = await _client
        .get(
          Uri.parse('${ApiConfig.baseUrl}/cases/$caseId/second-opinion-brief'),
        )
        .timeout(_llmTimeout);
    _checkSaved(response);
    return SecondOpinionBrief.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }

  void _checkSaved(http.Response response, {int expected = 200}) {
    if (response.statusCode == 404) throw CaseNotFoundException();
    if (response.statusCode == 502 || response.statusCode == 503) {
      throw AiUnavailableException();
    }
    if (response.statusCode != expected) {
      throw http.ClientException('HTTP ${response.statusCode}');
    }
  }
}

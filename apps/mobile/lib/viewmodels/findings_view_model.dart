import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/models/question.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/request_error.dart';
import 'package:flutter/foundation.dart';

class FindingsViewModel extends ChangeNotifier {
  FindingsViewModel(this._service, this._clinicCase, List<Finding> findings)
    : findings = [...findings];

  final CaseService _service;
  final ClinicCase _clinicCase;
  final List<Finding> findings;
  bool _disposed = false;

  bool isLoading = false;
  String? errorMessage;

  /// Terisi setelah [confirm] berhasil, null bila tidak ada yang perlu ditanyakan.
  Question? firstQuestion;

  void replace(int index, Finding finding) {
    findings[index] = finding;
    notifyListeners();
  }

  /// Mengembalikan true bila gejala yang sudah diperiksa tersimpan di server.
  Future<bool> confirm() async {
    if (isLoading) return false;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      await _service.confirmFindings(_clinicCase.id, findings);
      firstQuestion = await _service.nextQuestion(_clinicCase.id);
      return true;
    } on Exception catch (error) {
      errorMessage = requestErrorMessage(error);
      return false;
    } finally {
      isLoading = false;
      if (!_disposed) notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}

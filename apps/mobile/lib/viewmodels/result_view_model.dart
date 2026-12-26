import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/request_error.dart';
import 'package:flutter/foundation.dart';

class ResultViewModel extends ChangeNotifier {
  ResultViewModel(this._service, this._clinicCase);

  final CaseService _service;
  final ClinicCase _clinicCase;
  bool _disposed = false;

  AnalysisResult? result;
  String? errorMessage;

  Future<void> load() async {
    errorMessage = null;
    notifyListeners();
    try {
      result = await _service.runAnalysis(_clinicCase.id);
    } on Exception catch (error) {
      errorMessage = requestErrorMessage(
        error,
        fallback: 'Hasil belum bisa dimuat. Periksa koneksi, lalu coba lagi.',
      );
    }
    if (!_disposed) notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}

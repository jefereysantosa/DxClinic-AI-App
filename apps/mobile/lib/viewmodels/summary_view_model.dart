import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/second_opinion_brief.dart';
import 'package:dxclinic_mobile/services/brief_pdf_service.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/request_error.dart';
import 'package:flutter/foundation.dart';

class SummaryViewModel extends ChangeNotifier {
  SummaryViewModel(this._service, this._clinicCase, this._pdfService);

  final CaseService _service;
  final ClinicCase _clinicCase;
  final BriefPdfService _pdfService;
  bool _disposed = false;

  SecondOpinionBrief? brief;
  bool isSaving = false;
  String? errorMessage;

  Future<void> load() async {
    errorMessage = null;
    notifyListeners();
    try {
      brief = await _service.getBrief(_clinicCase.id);
    } on Exception catch (error) {
      errorMessage = requestErrorMessage(
        error,
        fallback:
            'Ringkasan belum bisa dimuat. Periksa koneksi, lalu coba lagi.',
      );
    }
    if (!_disposed) notifyListeners();
  }

  Future<void> save() async {
    final brief = this.brief;
    if (isSaving || brief == null) return;
    isSaving = true;
    errorMessage = null;
    notifyListeners();
    try {
      await _pdfService.save(brief);
    } on Exception catch (error) {
      debugPrint('PDF gagal dibuat: $error');
      errorMessage = 'PDF belum bisa dibuat. Coba lagi.';
    } finally {
      isSaving = false;
      if (!_disposed) notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}

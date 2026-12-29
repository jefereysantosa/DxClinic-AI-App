import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/question.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/request_error.dart';
import 'package:flutter/foundation.dart';

class QuestionViewModel extends ChangeNotifier {
  QuestionViewModel(this._service, this._clinicCase, this.question);

  final CaseService _service;
  final ClinicCase _clinicCase;
  bool _disposed = false;

  Question question;
  Answer? answer;
  bool isLoading = false;
  String? errorMessage;

  void choose(Answer value) {
    answer = value;
    notifyListeners();
  }

  bool get isEmergency => question.isRedFlag && answer == Answer.yes;

  String? validateAnswer() => answer == null ? 'Pilih satu jawaban.' : null;

  /// Menyimpan jawaban lalu memuat pertanyaan berikutnya. Mengembalikan true
  /// bila pertanyaan sudah habis atau jawabannya tanda bahaya.
  Future<bool> next() async {
    final answer = this.answer;
    if (isLoading || answer == null) return false;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      await _service.answerQuestion(_clinicCase.id, question.id, answer);
      if (isEmergency) return true;
      final following = await _service.nextQuestion(_clinicCase.id);
      if (following == null) return true;
      question = following;
      this.answer = null;
      return false;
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

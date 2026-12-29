enum Sex {
  male('Laki-laki'),
  female('Perempuan');

  const Sex(this.label);

  final String label;
}

enum RedFlag {
  severeBreathlessness('severe_breathlessness', 'Sesak berat'),
  severeChestPain(
    'severe_chest_pain',
    'Nyeri dada hebat atau dada terasa berat',
  ),
  heavyBloodCough('heavy_blood_cough', 'Batuk darah banyak'),
  confusionOrFainting('confusion_or_fainting', 'Bingung mendadak atau pingsan');

  const RedFlag(this.code, this.label);

  final String code;
  final String label;
}

class CaseIntake {
  const CaseIntake({
    required this.age,
    required this.sex,
    required this.story,
    required this.redFlags,
    this.medicalHistory,
    this.medications,
    this.examResults,
    this.initialDiagnosis,
    this.initialDiagnosisWhen,
  });

  factory CaseIntake.fromJson(Map<String, dynamic> json) => CaseIntake(
    age: json['age'] as int,
    sex: Sex.values.byName(json['sex'] as String),
    story: json['story'] as String,
    redFlags: {
      for (final flag in RedFlag.values)
        if ((json['red_flags'] as List<dynamic>).contains(flag.code)) flag,
    },
    medicalHistory: json['medical_history'] as String?,
    medications: json['medications'] as String?,
    examResults: json['exam_results'] as String?,
    initialDiagnosis: json['initial_diagnosis'] as String?,
    initialDiagnosisWhen: json['initial_diagnosis_when'] as String?,
  );

  final int age;
  final Sex sex;
  final String story;
  final Set<RedFlag> redFlags;
  final String? medicalHistory;
  final String? medications;
  final String? examResults;
  final String? initialDiagnosis;
  final String? initialDiagnosisWhen;

  Map<String, dynamic> toJson() => {
    'age': age,
    'sex': sex.name,
    'story': story,
    'medical_history': medicalHistory,
    'medications': medications,
    'exam_results': examResults,
    'initial_diagnosis': initialDiagnosis,
    'initial_diagnosis_when': initialDiagnosisWhen,
    'red_flags': [for (final flag in redFlags) flag.code],
  };
}

class AnalysisResult {
  const AnalysisResult({
    required this.isAbstained,
    required this.differentials,
    this.reflection,
  });

  factory AnalysisResult.fromJson(Map<String, dynamic> json) => AnalysisResult(
    isAbstained: json['status'] == 'abstained',
    differentials: [
      for (final item in json['differentials'] as List<dynamic>)
        Differential.fromJson(item as Map<String, dynamic>),
    ],
    reflection: json['reflection'] == null
        ? null
        : Reflection.fromJson(json['reflection'] as List<dynamic>),
  );

  final bool isAbstained;
  final List<Differential> differentials;

  /// Null bila pengguna tidak punya diagnosis awal untuk dibandingkan.
  final Reflection? reflection;

  int get otherScore =>
      100 - differentials.fold(0, (total, item) => total + item.score);
}

class Differential {
  const Differential({
    required this.disease,
    required this.score,
    required this.evidenceFor,
    required this.evidenceAgainst,
  });

  factory Differential.fromJson(Map<String, dynamic> json) => Differential(
    disease: json['disease'] as String,
    score: ((json['score'] as num) * 100).round(),
    evidenceFor: (json['evidence_for'] as List<dynamic>).cast(),
    evidenceAgainst: (json['evidence_against'] as List<dynamic>).cast(),
  );

  final String disease;

  /// Skor model 0 sampai 100, bukan peluang sakit.
  final int score;
  final List<String> evidenceFor;
  final List<String> evidenceAgainst;
}

/// Urutan penyakit tanpa dan dengan diagnosis awal, dari skor tertinggi.
class Reflection {
  const Reflection({required this.blinded, required this.anchored});

  factory Reflection.fromJson(List<dynamic> json) {
    final items = json.cast<Map<String, dynamic>>();
    List<String> orderBy(String key) => [
      for (final item in [
        ...items,
      ]..sort((a, b) => (b[key] as num).compareTo(a[key] as num)))
        item['disease'] as String,
    ];
    return Reflection(
      blinded: orderBy('blinded'),
      anchored: orderBy('anchored'),
    );
  }

  final List<String> blinded;
  final List<String> anchored;

  bool get isChanged => blinded.indexed.any((it) => anchored[it.$1] != it.$2);
}

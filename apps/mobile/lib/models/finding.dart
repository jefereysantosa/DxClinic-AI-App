class Finding {
  const Finding({
    required this.featureCode,
    required this.label,
    required this.isPresent,
    this.duration,
  });

  factory Finding.fromJson(Map<String, dynamic> json) => Finding(
    featureCode: json['feature_code'] as String,
    label: json['label'] as String,
    isPresent: json['value'] == 'yes',
    duration: json['duration'] as String?,
  );

  final String featureCode;
  final String label;
  final bool isPresent;
  final String? duration;

  Finding corrected({required bool isPresent, String? duration}) => Finding(
    featureCode: featureCode,
    label: label,
    isPresent: isPresent,
    duration: duration,
  );

  Map<String, dynamic> toJson() => {
    'feature_code': featureCode,
    'label': label,
    'value': isPresent ? 'yes' : 'no',
    'duration': duration,
  };
}

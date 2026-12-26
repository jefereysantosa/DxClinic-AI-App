class ClinicCase {
  const ClinicCase({required this.id, required this.status});

  factory ClinicCase.fromJson(Map<String, dynamic> json) => ClinicCase(
    id: json['case_id'] as String,
    status: json['status'] as String,
  );

  final String id;
  final String status;
}

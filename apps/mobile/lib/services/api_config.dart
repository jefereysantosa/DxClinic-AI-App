abstract final class ApiConfig {
  static const String baseUrl = String.fromEnvironment(
    'DXCLINIC_API_BASE_URL',
    defaultValue: 'http://localhost:8000/api/v1',
  );
}

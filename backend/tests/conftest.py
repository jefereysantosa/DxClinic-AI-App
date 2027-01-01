import pytest

from app.main import app
from app.schemas.case import Finding
from app.services.case_extraction import get_case_extractor
from app.services.case_reports import get_case_report_service


class StubCaseExtractor:
    def extract(self, intake):
        return [
            Finding(feature_code="E_201", label="Batuk", value="yes", duration="3 minggu"),
            Finding(feature_code="E_162", label="Berat badan turun", value="yes"),
            Finding(feature_code="E_89", label="Mudah lelah", value="yes"),
            Finding(feature_code="E_91", label="Demam", value="no"),
        ]


class StubCaseReportService:
    def generate(self, context):
        return None


@pytest.fixture(autouse=True)
def stub_case_extraction():
    app.dependency_overrides[get_case_extractor] = lambda: StubCaseExtractor()
    app.dependency_overrides[get_case_report_service] = lambda: StubCaseReportService()
    yield
    app.dependency_overrides.pop(get_case_extractor, None)
    app.dependency_overrides.pop(get_case_report_service, None)

from app.schemas.case import CaseIntake
from app.services.deidentification import deidentify_intake, deidentify_text


def test_deidentification_removes_direct_identifiers_and_preserves_clinical_text():
    intake = CaseIntake(
        age=45,
        sex="male",
        story=(
            "Nama saya Budi Santoso, email budi@example.com, telepon 0812 3456 7890, "
            "NIK 1234567890123456. Batuk dua hari."
        ),
        medical_history="Pemeriksaan oleh dr. Andi",
        medications="Obat batuk",
        exam_results="Alamat: Jalan Melati",
        initial_diagnosis="Bronkitis",
        initial_diagnosis_when="2 minggu lalu",
        red_flags=[],
    )

    safe = deidentify_intake(intake)

    assert "Budi Santoso" not in safe.story
    assert "budi@example.com" not in safe.story
    assert "0812 3456 7890" not in safe.story
    assert "1234567890123456" not in safe.story
    assert "Batuk dua hari" in safe.story
    assert "[NAME]" in safe.story
    assert "[EMAIL]" in safe.story
    assert "[PHONE]" in safe.story
    assert "[ID]" in safe.story
    assert safe.medical_history == "Pemeriksaan oleh [NAME]"
    assert safe.medications == "Obat batuk"
    assert safe.exam_results == "[ADDRESS]"
    assert safe.initial_diagnosis == "Bronkitis"
    assert safe.initial_diagnosis_when == "2 minggu lalu"
    assert safe.age == 45
    assert safe.sex == "male"
    assert "Budi Santoso" in intake.story


def test_deidentification_preserves_plain_text_and_optional_empty_fields():
    assert deidentify_text("Batuk selama dua hari.") == "Batuk selama dua hari."

    safe = deidentify_intake(
        CaseIntake(age=30, sex="female", story="Keluhan sintetis.", red_flags=[])
    )

    assert safe.medical_history is None
    assert safe.medications is None
    assert safe.exam_results is None
    assert safe.initial_diagnosis is None

# Semua model diimpor di sini agar terdaftar di Base.metadata untuk Alembic.
from app.models.case import Case
from app.models.finding import Finding
from app.models.question import Question

__all__ = ["Case", "Finding", "Question"]

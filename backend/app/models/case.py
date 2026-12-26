from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

SEXES = ("male", "female")
CASE_STATUSES = (
    "intake",
    "review",
    "analysis",
    "question",
    "done",
    "abstained",
    "safety_exit",
)


class Case(Base):
    __tablename__ = "cases"

    case_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    status: Mapped[str] = mapped_column(Enum(*CASE_STATUSES, name="case_status"), default="intake")

    # Kolom keluhan boleh kosong karena kasus dibuat saat persetujuan, sebelum keluhan diisi.
    age: Mapped[int | None]
    sex: Mapped[str | None] = mapped_column(Enum(*SEXES, name="sex"))
    story: Mapped[str | None] = mapped_column(Text)
    medical_history: Mapped[str | None] = mapped_column(Text)
    medications: Mapped[str | None] = mapped_column(Text)
    exam_results: Mapped[str | None] = mapped_column(Text)
    initial_diagnosis: Mapped[str | None] = mapped_column(String(150))
    initial_diagnosis_when: Mapped[str | None] = mapped_column(String(100))
    # NULL berarti belum diperiksa, daftar kosong berarti tidak ada tanda bahaya.
    red_flags: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))

    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    findings: Mapped[list["Finding"]] = relationship(  # noqa: F821
        back_populates="case", cascade="all, delete-orphan", passive_deletes=True
    )
    questions: Mapped[list["Question"]] = relationship(  # noqa: F821
        back_populates="case",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Question.order_no",
    )

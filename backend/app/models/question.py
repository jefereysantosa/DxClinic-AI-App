from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("case_id", "order_no"),)

    question_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(ForeignKey("cases.case_id", ondelete="CASCADE"))
    feature_code: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    order_no: Mapped[int]
    answer: Mapped[str | None] = mapped_column(String(50))
    # Kosong selama pertanyaan masih contoh dan belum dihitung active learning.
    acquisition_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 5))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    case: Mapped["Case"] = relationship(back_populates="questions")  # noqa: F821

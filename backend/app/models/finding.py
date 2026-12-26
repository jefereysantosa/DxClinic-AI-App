from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

FINDING_SOURCES = ("story", "checklist", "question")


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (UniqueConstraint("case_id", "feature_code"),)

    finding_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(ForeignKey("cases.case_id", ondelete="CASCADE"))
    feature_code: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(150))
    value: Mapped[str] = mapped_column(String(50))
    duration: Mapped[str | None] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(Enum(*FINDING_SOURCES, name="finding_source"))
    is_confirmed: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    case: Mapped["Case"] = relationship(back_populates="findings")  # noqa: F821

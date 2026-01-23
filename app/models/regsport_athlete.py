from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Integer, String, Date
from app.config.database import Base  # у тебя уже есть Base
from datetime import date

class RegsportAthlete(Base):
    __tablename__ = "regsport_athletes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    code: Mapped[str] = mapped_column(String, index=True)
    full_name: Mapped[str] = mapped_column(String, index=True)
    birthdate: Mapped[date] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(1))
    country: Mapped[str] = mapped_column(String(2))
    document: Mapped[str] = mapped_column(String, nullable=True)
    email: Mapped[str] = mapped_column(String, nullable=True)
    option_id: Mapped[int]
    option_title: Mapped[str] = mapped_column(String)
    region_name: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String)
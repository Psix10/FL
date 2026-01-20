"""
SQLAlchemy модели для результатов спортивных соревнований.
Версия: 2.0 (Асинхронная)
"""

from datetime import datetime
from enum import Enum
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum,
    Index, Text, CheckConstraint, UniqueConstraint
)
from app.config.database import Base


class ResultStatus(str, Enum):
    """Статусы результатов."""
    OK = "ok"
    DNF = "dnf"
    DQ = "dq"
    DNS = "dns"


class Result(Base):
    """Результаты спортсменов в отдельных дисциплинах."""
    
    __tablename__ = "results"
    
    id = Column(Integer, primary_key=True, index=True)
    entry_id = Column(Integer, ForeignKey("entries.id", ondelete="CASCADE"), 
                    nullable=False, index=True)
    
    # Основные данные результата
    time_ms = Column(Integer, nullable=True)
    status = Column(SQLEnum(ResultStatus), nullable=False, default=ResultStatus.OK, index=True)
    
    # Место и очки
    place = Column(Integer, nullable=True, index=True)
    points = Column(Integer, nullable=False, default=0)
    
    # Служебные поля
    recorded_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    recorded_by = Column(Integer, ForeignKey("judges.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, nullable=True)
    
    __table_args__ = (
        CheckConstraint("time_ms IS NULL OR time_ms > 0", name="ck_time_positive"),
        UniqueConstraint("entry_id", name="uq_result_per_entry"),
        Index("idx_results_entry_id", "entry_id"),
        Index("idx_results_status", "status"),
        Index("idx_results_place", "place"),
    )
    
    def __repr__(self):
        return f"<Result(id={self.id}, place={self.place}, points={self.points})>"


class FinalStandings(Base):
    """Итоговые результаты (дежурная таблица)."""
    
    __tablename__ = "final_standings"
    
    id = Column(Integer, primary_key=True, index=True)
    
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), 
                        nullable=False, index=True)
    discipline_id = Column(Integer, ForeignKey("disciplines.id", ondelete="CASCADE"), 
                        nullable=False)
    age_group_id = Column(Integer, ForeignKey("age_groups.id", ondelete="CASCADE"), 
                        nullable=False)
    
    athlete_id = Column(Integer, ForeignKey("athletes.id", ondelete="CASCADE"), 
                    nullable=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), 
                    nullable=True, index=True)
    
    place = Column(Integer, nullable=False, index=True)
    points = Column(Integer, nullable=False, default=0)
    time_ms = Column(Integer, nullable=True)
    
    completed_disciplines = Column(Integer, default=0)
    dnf_count = Column(Integer, default=0)
    dq_count = Column(Integer, default=0)
    dns_count = Column(Integer, default=0)
    
    calculated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    __table_args__ = (
        UniqueConstraint(
            "tournament_id", "discipline_id", "age_group_id", 
            "athlete_id", "team_id",
            name="uq_standing_per_discipline"
        ),
    )
    
    def __repr__(self):
        return f"<FinalStandings(place={self.place}, points={self.points})>"


class ResultAuditLog(Base):
    """Журнал всех изменений результатов."""
    
    __tablename__ = "result_audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    result_id = Column(Integer, ForeignKey("results.id", ondelete="CASCADE"), 
                    nullable=False, index=True)
    
    action = Column(String(50), nullable=False)
    field_name = Column(String(100), nullable=False)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    
    changed_by = Column(Integer, ForeignKey("judges.id", ondelete="SET NULL"), 
                    nullable=True)
    changed_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    reason = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<ResultAuditLog(action={self.action}, result_id={self.result_id})>"

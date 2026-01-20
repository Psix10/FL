"""
Модели турниров, дисциплин, возрастных групп.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from app.config.database import Base


class Tournament(Base):
    """Турнир."""
    
    __tablename__ = "tournaments"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=True)
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Tournament(id={self.id}, name={self.name})>"


class Discipline(Base):
    """Дисциплина (дистанция/номер)."""
    
    __tablename__ = "disciplines"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    distance = Column(Integer, nullable=True)  # в метрах
    description = Column(Text, nullable=True)
    is_relay = Column(Boolean, default=False)
    is_team_event = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Discipline(id={self.id}, name={self.name})>"


class AgeGroup(Base):
    """Возрастная группа."""
    
    __tablename__ = "age_groups"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    min_age = Column(Integer, nullable=False)
    max_age = Column(Integer, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<AgeGroup(id={self.id}, name={self.name})>"

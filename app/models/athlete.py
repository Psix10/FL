"""
Модели спортсменов и команд.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from app.config.database import Base


class Team(Base):
    """Команда (только для 18+)."""
    
    __tablename__ = "teams"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Team(id={self.id}, name={self.name})>"


class Athlete(Base):
    """Спортсмен."""
    
    __tablename__ = "athletes"
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(100), nullable=False, index=True)
    last_name = Column(String(100), nullable=False, index=True)
    
    age_group_id = Column(Integer, ForeignKey("age_groups.id", ondelete="CASCADE"), 
                         nullable=False, index=True)
    
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="SET NULL"), 
                    nullable=True, index=True)
    
    sex = Column(String(10), nullable=True)  # M, F
    birth_year = Column(Integer, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Athlete(id={self.id}, name={self.first_name} {self.last_name})>"

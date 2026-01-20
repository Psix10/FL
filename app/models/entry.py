"""
Модель заявок спортсменов на дисциплины.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, ForeignKey, DateTime, String, Boolean
from app.config.database import Base


class Entry(Base):
    """Заявка спортсмена на участие в дисциплине."""
    
    __tablename__ = "entries"
    
    id = Column(Integer, primary_key=True, index=True)
    
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), 
                          nullable=False, index=True)
    athlete_id = Column(Integer, ForeignKey("athletes.id", ondelete="CASCADE"), 
                       nullable=False, index=True)
    discipline_id = Column(Integer, ForeignKey("disciplines.id", ondelete="CASCADE"), 
                          nullable=False, index=True)
    age_group_id = Column(Integer, ForeignKey("age_groups.id", ondelete="CASCADE"), 
                         nullable=False, index=True)
    
    heat_id = Column(Integer, nullable=True)  # Номер заплыва/группы
    lane = Column(Integer, nullable=True)  # Дорожка/место
    
    is_registered = Column(Boolean, default=True)
    registered_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Entry(id={self.id}, athlete_id={self.athlete_id}, discipline_id={self.discipline_id})>"

"""
Модель судей.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text
from app.config.database import Base


class Judge(Base):
    """Судья."""
    
    __tablename__ = "judges"
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=True, unique=True)
    role = Column(String(100), nullable=True)  # Chief Judge, Timekeeper и т.д.
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Judge(id={self.id}, name={self.first_name} {self.last_name})>"

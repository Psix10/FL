"""
Экспорт всех моделей.
"""

from app.models.result import Base, Result, FinalStandings, ResultAuditLog
from app.models.tournament import Tournament, Discipline, AgeGroup
from app.models.athlete import Team, Athlete
from app.models.judge import Judge
from app.models.entry import Entry

__all__ = [
    "Base",
    "Result",
    "FinalStandings",
    "ResultAuditLog",
    "Tournament",
    "Discipline",
    "AgeGroup",
    "Team",
    "Athlete",
    "Judge",
    "Entry",
    "Regsport_athlete",
]

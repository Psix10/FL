
from typing import Optional, List
from pydantic import BaseModel, Field, validator, field_validator
from datetime import datetime, date
from enum import Enum


class ResultStatusEnum(str, Enum):
    """Статусы результатов."""
    OK = "ok"
    DNF = "dnf"
    DQ = "dq"
    DNS = "dns"


# ============================================================================
# REQUEST SCHEMAS (для входящих данных)
# ============================================================================

class ResultTimeInput(BaseModel):
    """Ввод результата со временем."""
    entry_id: int = Field(..., description="ID заявки")
    time_ms: Optional[int] = Field(None, description="Время в миллисекундах")
    status: ResultStatusEnum = Field(ResultStatusEnum.OK, description="Статус результата")
    notes: Optional[str] = Field(None, description="Заметки судьи")
    
    @validator("time_ms")
    def validate_time(cls, v):
        if v is not None and v <= 0:
            raise ValueError("Время должно быть положительным")
        if v is not None and v > 3600000:  # 1 час
            raise ValueError("Время не может быть более 1 часа")
        return v


class ResultBulkImportInput(BaseModel):
    """Массовый импорт результатов."""
    tournament_id: int
    discipline_id: int
    age_group_id: int
    results: List[ResultTimeInput]
    recorded_by_judge_id: int


class ResultUpdateInput(BaseModel):
    """Обновление результата."""
    time_ms: Optional[int] = None
    status: Optional[ResultStatusEnum] = None
    notes: Optional[str] = None


# ============================================================================
# RESPONSE SCHEMAS (для исходящих данных)
# ============================================================================

class ResultOutput(BaseModel):
    """Вывод одного результата."""
    id: int
    entry_id: int
    time_ms: Optional[int]
    status: ResultStatusEnum
    place: Optional[int]
    points: int
    recorded_at: datetime
    notes: Optional[str]
    
    class Config:
        from_attributes = True


class AthleteResultOutput(BaseModel):
    """Результат с информацией о спортсмене."""
    id: int
    athlete_name: str
    age_group: str
    time_ms: Optional[int]
    status: ResultStatusEnum
    place: Optional[int]
    points: int


class DisciplineResultsOutput(BaseModel):
    """Результаты по дисциплине."""
    discipline_name: str
    age_group: str
    results: List[AthleteResultOutput]


class RegsportAthleteIn(BaseModel):
    birthdate: date
    code: str
    country: str
    document: Optional[str] = None
    email: Optional[str] = None
    full_name: str
    gender: str
    option_id: int
    option_title: str
    region_name: Optional[str] = None
    status: str
class RegsportAthleteOut(RegsportAthleteIn):
    id: int

    class Config:
        from_attributes = True

class PlacingsOutput(BaseModel):
    """Размещение спортсмена в дисциплине."""
    place: int
    points: int
    time_ms: Optional[int]
    status: ResultStatusEnum


class PersonalStandingItem(BaseModel):
    athlete_id: int
    athlete_name: str
    points: int
    place: int
    completed_disciplines: int
    dnf_count: int
    dq_count: int
    dns_count: int

class PersonalStandingsOutput(BaseModel):
    tournament_id: int
    standings: List[PersonalStandingItem]


class TeamStandingsOutput(BaseModel):
    """Командный зачет (18+ лет)."""
    team_id: int
    team_name: str
    total_points: int
    members_count: int
    placements: List[PlacingsOutput]


class TournamentResultsOutput(BaseModel):
    """Полный результат турнира."""
    tournament_id: int
    personal_standings: List[PersonalStandingsOutput]
    team_standings: List[TeamStandingsOutput]
    calculated_at: datetime


class ResultAuditLogOutput(BaseModel):
    """Запись аудита."""
    id: int
    result_id: int
    action: str
    field_name: str
    old_value: Optional[str]
    new_value: Optional[str]
    changed_by: Optional[int]
    changed_at: datetime
    reason: Optional[str]
    
    class Config:
        from_attributes = True


class ResultHistoryOutput(BaseModel):
    """История всех изменений результата."""
    result_id: int
    athlete_name: str
    discipline_name: str
    changes: List[ResultAuditLogOutput]

class ResultInput(BaseModel):
    entry_id: int
    raw_time: str | None = None   # формат "MM:SS:ms"
    status: str = "ok"

    @field_validator("raw_time")
    def validate_time(cls, v):
        if v is None:
            return v
        parts = v.split(":")
        if len(parts) != 3:
            raise ValueError("Формат времени должен быть MM:SS:ms, например 00:45:32")
        mm, ss, ms = parts
        if not (mm.isdigit() and ss.isdigit() and ms.isdigit()):
            raise ValueError("Время должно содержать только цифры")
        return v

class AthleteCreate(BaseModel):
    first_name: str
    last_name: str
    team_id: int | None = None
    sex: str | None = None
    birth_year: int | None = None

class AthleteUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    team_id: int | None = None
    sex: str | None = None
    birth_year: int | None = None

class AthleteOut(BaseModel):
    id: int
    first_name: str
    last_name: str
    age_group_id: int
    team_id: int | None
    sex: str | None
    birth_year: int | None

    class Config:
        from_attributes = True
    




class EntryCreate(BaseModel):
    athlete_id: int
    discipline_id: int
    heat_id: Optional[int] = None
    lane: Optional[int] = None

class EntryOut(BaseModel):
    id: int
    tournament_id: int
    athlete_id: int
    discipline_id: int
    heat_id: Optional[int]
    lane: Optional[int]

    class Config:
        from_attributes = True
        
        

class DisciplineCreateItem(BaseModel):
    name: str
    distance: Optional[int] = None
    is_relay: bool = False
    is_team_event: bool = False
    description: Optional[str] = None


class DisciplineBulkCreateRequest(BaseModel):
    disciplines: List[DisciplineCreateItem]
"""
Асинхронные сервисы для расчета результатов.
Версия: 2.0
"""
import httpx


from typing import List, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case, desc, delete
from datetime import datetime

from app.models.result import Result, ResultStatus, FinalStandings, ResultAuditLog
from app.models.entry import Entry
from app.models.athlete import Athlete
from app.models.regsport_athlete import RegsportAthlete
from app.config.results_config import ResultsConfig
from app.results.schemas import RegsportAthleteIn

# Система очков
PLACE_POINTS_STANDARD = {
    1: 25, 2: 22, 3: 20, 4: 18, 5: 16,
    6: 15, 7: 14, 8: 13, 9: 12, 10: 11, 11: 10, 12: 9
}

PLACE_POINTS_STANDARD = ResultsConfig.PLACE_POINTS_STANDARD
PLACE_POINTS_RELAY = ResultsConfig.PLACE_POINTS_RELAY
TEAM_DISCIPLINE_ID = ResultsConfig.TEAM_STANDINGS_DISCIPLINE_ID  # добавить в конфиг
TEAM_AGE_GROUP_ID = ResultsConfig.TEAM_STANDINGS_AGE_GROUP_ID

class ResultCalculationService:
    """Асинхронный сервис расчета мест и очков."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def calculate_discipline_standings(
        self,
        tournament_id: int,
        discipline_id: int,
        age_group_id: int,
        is_relay: bool = False,
    ) -> Dict:
        """Пересчитывает места и очки для дисциплины в рамках турнира и возрастной группы."""

        query = (
            select(Result)
            .join(Entry, Entry.id == Result.entry_id)
            .where(Entry.tournament_id == tournament_id)
            .where(Entry.discipline_id == discipline_id)
            .where(Entry.age_group_id == age_group_id)
            .where(Result.status == ResultStatus.OK)
            .where(Result.time_ms.isnot(None))
            .order_by(Result.time_ms.asc())
        )
        res = await self.db.execute(query)
        results: List[Result] = res.scalars().all()

        points_map = PLACE_POINTS_RELAY if is_relay else PLACE_POINTS_STANDARD

        for place, r in enumerate(results, start=1):
            r.place = place
            r.points = points_map.get(place, 0)

        await self.db.commit()

        return {
            "tournament_id": tournament_id,
            "discipline_id": discipline_id,
            "age_group_id": age_group_id,
            "results_updated": len(results),
            "calculated_at": datetime.utcnow(),
        }

    async def calculate_personal_standings(
        self,
        athlete_id: int,
        tournament_id: int,
    ) -> Dict:
        """Рассчитывает личный зачет спортсмена в турнире."""

        query = (
            select(Result)
            .join(Entry, Entry.id == Result.entry_id)
            .where(Entry.athlete_id == athlete_id)
            .where(Entry.tournament_id == tournament_id)
        )
        res = await self.db.execute(query)
        results: List[Result] = res.scalars().all()

        total_points = sum(
            r.points for r in results
            if r.status == ResultStatus.OK
        )

        disciplines_completed = len(
            {r.entry_id for r in results if r.status == ResultStatus.OK}
        )

        return {
            "athlete_id": athlete_id,
            "tournament_id": tournament_id,
            "total_points": total_points,
            "disciplines_completed": disciplines_completed,
        }

    async def calculate_team_standings(
        self,
        team_id: int,
        tournament_id: int,
    ) -> Dict:
        """Рассчитывает командный зачет (18+ лет) по турниру."""

        query = (
            select(Result)
            .join(Entry, Entry.id == Result.entry_id)
            .join(Athlete, Athlete.id == Entry.athlete_id)
            .where(Entry.tournament_id == tournament_id)
            .where(Athlete.team_id == team_id)
        )
        res = await self.db.execute(query)
        results: List[Result] = res.scalars().all()
        total_points = sum(
            r.points for r in results
            if r.status == ResultStatus.OK
        )

        return {
            "team_id": team_id,
            "tournament_id": tournament_id,
            "total_points": total_points,
        }
    
    async def finalize_standings(self, tournament_id: int) -> Dict:
        """
        Финализирует итоги турнира:
        - собирает суммарные очки по спортсменам и командам;
        - записывает FinalStandings;
        - проставляет места по итоговым очкам.
        """
        # 0. Удаляем старые итоги по турниру
        res = await self.db.execute(
            select(FinalStandings).where(FinalStandings.tournament_id == tournament_id)
        )
        old_items = res.scalars().all()
        for item in old_items:
            await self.db.delete(item)
        await self.db.commit()

        # 1. ЛИЧНЫЙ ЗАЧЁТ: суммируем по athlete_id + его age_group_id
        personal_query = (
            select(
                Entry.athlete_id,
                Athlete.age_group_id,
                func.sum(
                    case(
                        (Result.status == ResultStatus.OK, Result.points),
                        else_=0,
                    )
                ).label("total_points"),
                func.count(
                    case(
                        (Result.status == ResultStatus.OK, 1),
                        else_=None,
                    )
                ).label("completed_disciplines"),
                func.sum(
                    case(
                        (Result.status == ResultStatus.DNF, 1),
                        else_=0,
                    )
                ).label("dnf_count"),
                func.sum(
                    case(
                        (Result.status == ResultStatus.DQ, 1),
                        else_=0,
                    )
                ).label("dq_count"),
                func.sum(
                    case(
                        (Result.status == ResultStatus.DNS, 1),
                        else_=0,
                    )
                ).label("dns_count"),
            )
            .join(Entry, Entry.id == Result.entry_id)
            .join(Athlete, Athlete.id == Entry.athlete_id)
            .where(Entry.tournament_id == tournament_id)
            .group_by(Entry.athlete_id, Athlete.age_group_id)
        )

        res = await self.db.execute(personal_query)
        personal_rows = res.all()

        for row in personal_rows:
            if row.athlete_id is None:
                continue
            # discipline_id тут условный — используем служебный id для итогового зачёта
            fs = FinalStandings(
                tournament_id=tournament_id,
                discipline_id=ResultsConfig.TEAM_STANDINGS_DISCIPLINE_ID,
                age_group_id=row.age_group_id,
                athlete_id=row.athlete_id,
                team_id=None,
                place=0,  # проставим ниже
                points=row.total_points or 0,
                time_ms=None,
                completed_disciplines=row.completed_disciplines or 0,
                dnf_count=row.dnf_count or 0,
                dq_count=row.dq_count or 0,
                dns_count=row.dns_count or 0,
            )
            self.db.add(fs)

        await self.db.commit()

        # 2. КОМАНДНЫЙ ЗАЧЁТ: суммируем по team_id (age_group можно взять, например, как 4 = 18+ или из конфига)
        team_query = (
            select(
                Athlete.team_id,
                func.sum(
                    case(
                        (Result.status == ResultStatus.OK, Result.points),
                        else_=0,
                    )
                ).label("total_points"),
            )
            .join(Entry, Entry.id == Result.entry_id)
            .join(Athlete, Athlete.id == Entry.athlete_id)
            .where(Entry.tournament_id == tournament_id)
            .where(Athlete.team_id.isnot(None))
            .group_by(Athlete.team_id)
        )

        res = await self.db.execute(team_query)
        team_rows = res.all()

        for row in team_rows:
            if row.team_id is None:
                continue
            fs = FinalStandings(
                tournament_id=tournament_id,
                discipline_id=ResultsConfig.TEAM_STANDINGS_DISCIPLINE_ID,
                age_group_id=4,  # или другой фиксированный id для командного зачёта
                athlete_id=None,
                team_id=row.team_id,
                place=0,
                points=row.total_points or 0,
                time_ms=None,
                completed_disciplines=0,
                dnf_count=0,
                dq_count=0,
                dns_count=0,
            )
            self.db.add(fs)

        await self.db.commit()

        # 3. Проставляем места по суммарным очкам
        res = await self.db.execute(
            select(FinalStandings)
            .where(FinalStandings.tournament_id == tournament_id)
            .order_by(FinalStandings.points.desc())
        )
        standings = res.scalars().all()

        for place, standing in enumerate(standings, start=1):
            standing.place = place

        await self.db.commit()

        return {
            "tournament_id": tournament_id,
            "standings_finalized": len(standings),
            "finalized_at": datetime.utcnow(),
        }





class ResultValidationService:
    """Асинхронный сервис валидации."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def validate_result(
        self,
        time_ms: Optional[int],
        status: str
    ) -> tuple[bool, List[str]]:
        """Валидирует результат."""
        
        errors = []
        
        if status not in ["ok", "dnf", "dq", "dns"]:
            errors.append(f"Неправильный статус: {status}")
        
        if status == "ok":
            if time_ms is None:
                errors.append("Для статуса OK необходимо время")
            elif time_ms <= 0:
                errors.append("Время должно быть положительным")
            elif time_ms > 3600000:
                errors.append("Время не может быть более 1 часа")
        
        return len(errors) == 0, errors
    
    async def validate_discipline_results(
        self,
        discipline_id: int,
        age_group_id: int
    ) -> tuple[bool, List[str]]:
        """Валидирует все результаты по дисциплине."""
        
        query = select(Result)
        result = await self.db.execute(query)
        results = result.scalars().all()
        
        errors = []
        
        for res in results:
            is_valid, result_errors = await self.validate_result(
                res.time_ms,
                res.status
            )
            if not is_valid:
                errors.extend(result_errors)
        
        return len(errors) == 0, errors


class ResultAuditService:
    """Асинхронный сервис логирования."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def log_result_change(
        self,
        result_id: int,
        action: str,
        field_name: str,
        old_value: Optional[str],
        new_value: Optional[str],
        changed_by: Optional[int] = None,
        reason: Optional[str] = None
    ) -> None:
        """Логирует изменение результата."""
        
        log_entry = ResultAuditLog(
            result_id=result_id,
            action=action,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            changed_by=changed_by,
            changed_at=datetime.utcnow(),
            reason=reason
        )
        
        self.db.add(log_entry)
        await self.db.commit()
    
    async def get_result_history(self, result_id: int) -> List[ResultAuditLog]:
        """Получает историю изменений результата."""
        
        query = select(ResultAuditLog)\
            .where(ResultAuditLog.result_id == result_id)\
            .order_by(ResultAuditLog.changed_at.desc())
        
        result = await self.db.execute(query)
        return result.scalars().all()


REGSPORT_URL = "https://regsport.pro/api/members/eb8ea0db-4b18-4934-91ac-802d8d7e461b"


async def import_regsport_athletes(db: AsyncSession) -> int:
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(REGSPORT_URL)
    resp.raise_for_status()

    raw = resp.json()

    # очищаем старые данные (если хочешь накапливать — убери этот блок)
    await db.execute(delete(RegsportAthlete))

    count = 0
    for item in raw:
        data = RegsportAthleteIn.model_validate(item)
        db.add(RegsportAthlete(**data.model_dump()))
        count += 1

    await db.commit()
    return count
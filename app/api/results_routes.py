"""
REST API эндпоинты для работы с результатами.
Версия: 2.0 (адаптация под структуру app.* и async-сессию)
"""
from pydantic import BaseModel
from sqlalchemy import select
from fastapi import APIRouter, File, UploadFile, Query, HTTPException, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import tempfile
import os

from app.config.database import get_db
from app.results.schemas import (
    ResultTimeInput, ResultBulkImportInput, ResultOutput,
    DisciplineResultsOutput, ResultsImportReport,
    PersonalStandingsOutput, TeamStandingsOutput,
    ResultAuditLogOutput, ResultInput,
)
from app.results.services import (
    ResultCalculationService, ResultValidationService,
    ResultAuditService
)
from app.results.import_service import ResultImportService
from app.models.result import Result, ResultStatus
from app.models.entry import Entry
from app.models.tournament import Discipline
from app.models.tournament import AgeGroup
from app.models.athlete import Athlete, Team
from app.models.result import FinalStandings
from app.config.results_config import ResultsConfig
router = APIRouter(
    prefix="/tournaments/{tournament_id}/results",
    tags=["results"],
)

# ============================================================================
# ИМПОРТ РЕЗУЛЬТАТОВ
# ============================================================================

@router.post("/import/excel", response_model=ResultsImportReport)
async def import_results_excel(
    tournament_id: int,
    file: UploadFile = File(...),
    discipline_id: int = Query(...),
    age_group_id: int = Query(...),
    judge_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Импортирует результаты из Excel файла."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        import_service = ResultImportService(db=db)
        result = await import_service.import_from_excel(
            file_path=tmp_path,
            tournament_id=tournament_id,
            discipline_id=discipline_id,
            age_group_id=age_group_id,
            recorded_by_judge_id=judge_id,
        )

        os.unlink(tmp_path)

        return ResultsImportReport(**result)

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/import/csv", response_model=ResultsImportReport)
async def import_results_csv(
    tournament_id: int,
    file: UploadFile = File(...),
    discipline_id: int = Query(...),
    age_group_id: int = Query(...),
    judge_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Импортирует результаты из CSV файла."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        import_service = ResultImportService(db=db)
        result = await import_service.import_from_csv(
            file_path=tmp_path,
            tournament_id=tournament_id,
            discipline_id=discipline_id,
            age_group_id=age_group_id,
            recorded_by_judge_id=judge_id,
        )

        os.unlink(tmp_path)

        return ResultsImportReport(**result)

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/import/bulk", response_model=ResultsImportReport)
async def import_results_bulk(
    tournament_id: int,
    data: ResultBulkImportInput,
    db: AsyncSession = Depends(get_db),
):
    """Импортирует результаты из JSON."""
    try:
        import_service = ResultImportService(db=db)
        result = await import_service.import_from_api(
            data=[r.dict() for r in data.results]
        )
        return ResultsImportReport(**result)

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============================================================================
# РАСЧЕТ РЕЗУЛЬТАТОВ
# ============================================================================

@router.post("/calculate/discipline/{discipline_id}")
async def calculate_discipline_standings(
    tournament_id: int,
    discipline_id: int,
    age_group_id: int = Query(...),
    is_relay: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    """Пересчитывает места и очки для дисциплины."""
    try:
        service = ResultCalculationService(db)
        return await service.calculate_discipline_standings(
            tournament_id=tournament_id,
            discipline_id=discipline_id,
            age_group_id=age_group_id,
            is_relay=is_relay,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



@router.post("/calculate/personal/{athlete_id}")
async def calculate_personal_standings(
    tournament_id: int,
    athlete_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Пересчитывает личный зачет спортсмена."""
    try:
        service = ResultCalculationService(db)
        return await service.calculate_personal_standings(
            athlete_id=athlete_id,
            tournament_id=tournament_id,
        )

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/calculate/team/{team_id}")
async def calculate_team_standings(
    tournament_id: int,
    team_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Пересчитывает командный зачет."""
    try:
        service = ResultCalculationService(db)
        return await service.calculate_team_standings(
            team_id=team_id,
            tournament_id=tournament_id,
        )

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/actions/finalize")
async def finalize_standings(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Финализирует итоги турнира."""
    try:
        calc_service = ResultCalculationService(db)
        result = await calc_service.finalize_standings(tournament_id=tournament_id)
        return result

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============================================================================
# ВАЛИДАЦИЯ
# ============================================================================

@router.get("/validate/discipline/{discipline_id}")
async def validate_discipline_results(
    tournament_id: int,
    discipline_id: int,
    age_group_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Проверяет результаты по дисциплине."""
    try:
        validator = ResultValidationService(db=db)
        is_valid, errors = await validator.validate_discipline_results(
            discipline_id=discipline_id,
            age_group_id=age_group_id,
        )
        return {"is_valid": is_valid, "errors": errors}

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============================================================================
# ПОЛУЧЕНИЕ РЕЗУЛЬТАТОВ
# ============================================================================

@router.get("/discipline/{discipline_id}", response_model=DisciplineResultsOutput)
async def get_discipline_results(
    tournament_id: int,
    discipline_id: int,
    age_group_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Получает результаты по дисциплине и возрастной группе."""
    # 1. Берём дисциплину и ВГ (для заголовка)
    disc_res = await db.execute(
        select(Discipline).where(Discipline.id == discipline_id)
    )
    discipline = disc_res.scalar_one_or_none()
    if not discipline:
        raise HTTPException(status_code=404, detail="Discipline not found")

    ag_res = await db.execute(
        select(AgeGroup).where(AgeGroup.id == age_group_id)
    )
    age_group = ag_res.scalar_one_or_none()
    if not age_group:
        raise HTTPException(status_code=404, detail="Age group not found")

    # 2. Берём результаты с привязкой к Entry и Athlete
    stmt = (
        select(Result, Athlete)
        .join(Entry, Entry.id == Result.entry_id)
        .join(Athlete, Athlete.id == Entry.athlete_id)
        .where(Entry.tournament_id == tournament_id)
        .where(Entry.discipline_id == discipline_id)
        .where(Entry.age_group_id == age_group_id)
    )

    res = await db.execute(stmt)
    rows = res.all()  # список кортежей (Result, Athlete)

    results_out = []
    for r, athlete in rows:
        results_out.append({
            "id": r.id,
            "athlete_name": f"{athlete.last_name} {athlete.first_name}",
            "age_group": age_group.name,
            "time_ms": r.time_ms,
            "status": r.status.value.lower(),
            "place": r.place,
            "points": r.points,
        })

    return DisciplineResultsOutput(
        discipline_name=discipline.name,
        age_group=age_group.name,
        results=results_out,
    )


@router.get("/")
async def get_all_results(
    tournament_id: int,
    discipline_id: Optional[int] = None,
    athlete_id: Optional[int] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Получает все результаты с фильтрами."""
    stmt = (
        select(Result)
        .join(Entry)
        .where(Entry.tournament_id == tournament_id)
    )

    if discipline_id is not None:
        stmt = stmt.where(Entry.discipline_id == discipline_id)

    if athlete_id is not None:
        stmt = stmt.where(Entry.athlete_id == athlete_id)

    if status is not None:
        stmt = stmt.where(Result.status == ResultStatus(status.lower()))

    res = await db.execute(stmt)
    rows = res.scalars().all()

    return {
        "tournament_id": tournament_id,
        "total_results": len(rows),
        "results": [
            {
                "id": r.id,
                "entry_id": r.entry_id,
                "time_ms": r.time_ms,
                "status": r.status.value.lower(),
                "place": r.place,
                "points": r.points,
            }
            for r in rows
        ],
    }


@router.get("/{result_id}", response_model=ResultOutput)
async def get_result(
    tournament_id: int,
    result_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Получает один результат по ID в рамках турнира."""
    stmt = (
        select(Result)
        .join(Entry, Entry.id == Result.entry_id)
        .where(Result.id == result_id)
        .where(Entry.tournament_id == tournament_id)
    )

    res = await db.execute(stmt)
    result = res.scalar_one_or_none()
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")

    return result  # Pydantic ResultOutput отработает через from_attributes

# ============================================================================
# ИСТОРИЯ ИЗМЕНЕНИЙ
# ============================================================================

@router.get("/{result_id}/history", response_model=List[ResultAuditLogOutput])
async def get_result_history(
    tournament_id: int,
    result_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Получает историю изменений результата."""
    try:
        audit_service = ResultAuditService(db=db)
        history = await audit_service.get_result_history(result_id)
        return [ResultAuditLogOutput.from_orm(h) for h in history]

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def parse_time_to_ms(raw: str | None) -> int | None:
    """Преобразует строку MM:SS:ms в миллисекунды."""
    if raw is None or raw == "":
        return None
    try:
        mm_str, ss_str, ms_str = raw.split(":")
        mm = int(mm_str)
        ss = int(ss_str)
        ms = int(ms_str)

        if not (0 <= ss < 60):
            raise ValueError("Секунды должны быть от 0 до 59")

        return (mm * 60 + ss) * 1000 + ms
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Неверный формат времени. Используйте MM:SS:ms, пример: 00:45:32",
        )


@router.post("/manual")
async def add_manual_result(
    tournament_id: int,
    data: ResultInput,
    db: AsyncSession = Depends(get_db),
):
    from app.models.entry import Entry

    # проверяем заявку
    res = await db.execute(
        select(Entry).where(Entry.id == data.entry_id)
    )
    entry = res.scalar_one_or_none()
    if not entry or entry.tournament_id != tournament_id:
        raise HTTPException(status_code=404, detail="Entry not found in this tournament")

    time_ms = parse_time_to_ms(data.raw_time)

    # проверяем, нет ли уже результата
    res2 = await db.execute(
        select(Result).where(Result.entry_id == data.entry_id)
    )
    existing = res2.scalar_one_or_none()
    if existing:
        existing.time_ms = time_ms
        existing.status = ResultStatus(data.status.lower())
        await db.commit()
        await db.refresh(existing)
        return {"updated": True, "result_id": existing.id}

    result = Result(
        entry_id=data.entry_id,
        time_ms=time_ms,
        status=ResultStatus(data.status.lower()),
    )
    db.add(result)
    await db.commit()
    await db.refresh(result)
    return {"created": True, "result_id": result.id}

@router.get("/heats/{discipline_id}")
async def get_heats_results(
    tournament_id: int,
    discipline_id: int,
    age_group_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Все заплывы по дисциплине и возрастной группе:
    заявки + результаты + дорожки.
    """
    stmt = (
        select(Entry, Athlete, Result)
        .join(Athlete, Athlete.id == Entry.athlete_id)
        .outerjoin(Result, Result.entry_id == Entry.id)
        .where(Entry.tournament_id == tournament_id)
        .where(Entry.discipline_id == discipline_id)
        .where(Entry.age_group_id == age_group_id)
        .order_by(Entry.heat_id, Entry.lane)
    )

    res = await db.execute(stmt)
    rows = res.all()  # (Entry, Athlete, Result | None)

    heats: dict[int, list[dict]] = {}
    for entry, athlete, result in rows:
        heat_id = entry.heat_id or 0
        heats.setdefault(heat_id, []).append({
            "entry_id": entry.id,
            "heat_id": entry.heat_id,
            "lane": entry.lane,
            "athlete_id": athlete.id,
            "athlete_name": f"{athlete.last_name} {athlete.first_name}",
            "time_ms": result.time_ms if result else None,
            "status": result.status.value.lower() if result else None,
            "points": result.points if result else 0,
        })

    return {
        "tournament_id": tournament_id,
        "discipline_id": discipline_id,
        "age_group_id": age_group_id,
        "heats": [
            {"heat_id": hid, "results": items}
            for hid, items in sorted(heats.items(), key=lambda x: x[0])
        ],
    }

@router.get("/all/enriched")
async def get_all_results_enriched(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Все результаты турнира с ФИО, дисциплиной, возрастной группой.
    Подходит для общего протокола.
    """
    stmt = (
        select(Result, Entry, Athlete, Discipline, AgeGroup)
        .join(Entry, Entry.id == Result.entry_id)
        .join(Athlete, Athlete.id == Entry.athlete_id)
        .join(Discipline, Discipline.id == Entry.discipline_id)
        .join(AgeGroup, AgeGroup.id == Entry.age_group_id)
        .where(Entry.tournament_id == tournament_id)
        .order_by(Discipline.id, AgeGroup.id, Result.place.nulls_last(), Result.time_ms)
    )

    res = await db.execute(stmt)
    rows = res.all()

    out = []
    for result, entry, athlete, disc, ag in rows:
        out.append({
            "result_id": result.id,
            "entry_id": entry.id,
            "tournament_id": entry.tournament_id,
            "discipline_id": disc.id,
            "discipline_name": disc.name,
            "age_group_id": ag.id,
            "age_group_name": ag.name,
            "athlete_id": athlete.id,
            "athlete_name": f"{athlete.last_name} {athlete.first_name}",
            "time_ms": result.time_ms,
            "status": result.status.value.lower(),
            "place": result.place,
            "points": result.points,
        })

    return {
        "tournament_id": tournament_id,
        "total_results": len(out),
        "results": out,
    }

@router.get("/standings/personal", response_model=PersonalStandingsOutput)
async def get_personal_standings(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Личный зачёт по турниру (по всем дисциплинам).
    Ожидается, что предварительно вызван /calculate/personal/... или /finalize.
    """
    stmt = (
        select(FinalStandings, Athlete)
        .join(Athlete, Athlete.id == FinalStandings.athlete_id)
        .where(FinalStandings.tournament_id == tournament_id)
        .where(FinalStandings.athlete_id.isnot(None))
        .order_by(FinalStandings.points.desc())
    )

    res = await db.execute(stmt)
    rows = res.all()

    items = []
    for fs, athlete in rows:
        items.append({
            "athlete_id": athlete.id,
            "athlete_name": f"{athlete.last_name} {athlete.first_name}",
            "points": fs.points,
            "place": fs.place,
            "completed_disciplines": fs.completed_disciplines,
            "dnf_count": fs.dnf_count,
            "dq_count": fs.dq_count,
            "dns_count": fs.dns_count,
        })

    return PersonalStandingsOutput(
        tournament_id=tournament_id,
        standings=items,
    )

@router.get("/standings/team")
async def get_team_standings(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Командный зачёт по турниру.
    """
    stmt = (
        select(FinalStandings, Team)
        .join(Team, Team.id == FinalStandings.team_id)
        .where(FinalStandings.tournament_id == tournament_id)
        .where(FinalStandings.team_id.isnot(None))
        .where(FinalStandings.discipline_id == ResultsConfig.TEAM_STANDINGS_DISCIPLINE_ID)
        .order_by(FinalStandings.points.desc())
    )
    res = await db.execute(stmt)
    rows = res.all()

    items = []
    for fs, team in rows:
        items.append({
            "team_id": team.id,
            "team_name": team.name,
            "points": fs.points,
            "place": fs.place,
        })

    return {
        "tournament_id": tournament_id,
        "standings": items,
    }
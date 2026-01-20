from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from datetime import datetime

from app.config.database import get_db
from app.models.entry import Entry
from app.results.schemas import EntryOut, EntryCreate
from app.models.athlete import Athlete
from app.config.results_config import ResultsConfig

router = APIRouter(prefix="/tournaments/{tournament_id}/entries", tags=["entries"])


@router.post("/", response_model=EntryOut)
async def create_entry(
    tournament_id: int,
    data: EntryCreate,
    db: AsyncSession = Depends(get_db),
):
    # 1. Достаём атлета
    res = await db.execute(select(Athlete).where(Athlete.id == data.athlete_id))
    athlete = res.scalar_one_or_none()
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found")

    # 2. Считаем возраст и возрастную группу
    if athlete.birth_year is None:
        raise HTTPException(status_code=400, detail="Athlete has no birth_year")

    current_year = datetime.now().year
    age = current_year - athlete.birth_year
    age_group_id = ResultsConfig.get_age_group_by_age(age)
    if age_group_id is None:
        raise HTTPException(status_code=400, detail="Not found age group for athlete")

    # 3. Создаём заявку
    entry = Entry(
        tournament_id=tournament_id,
        athlete_id=data.athlete_id,
        discipline_id=data.discipline_id,
        age_group_id=age_group_id,
        heat_id=data.heat_id,
        lane=data.lane,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/", response_model=List[EntryOut])
async def list_entries(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Entry).where(Entry.tournament_id == tournament_id)
    )
    entries = res.scalars().all()
    return entries

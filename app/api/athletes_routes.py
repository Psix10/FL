from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from typing import List
from datetime import datetime

from app.config.database import get_db
from app.models.athlete import Athlete
from app.results.schemas import AthleteResultOutput, AthleteCreate, AthleteOut, AthleteUpdate  # можно сделать отдельные схемы
from app.config.results_config import ResultsConfig

router = APIRouter(prefix="/athletes", tags=["athletes"])

@router.post("/", response_model=AthleteOut)
async def create_athlete(
    data: AthleteCreate,
    db: AsyncSession = Depends(get_db),
):
    current_year = datetime.now().year
    age = current_year - data.birth_year
    age_group_id = ResultsConfig.get_age_group_by_age(age)
    if age_group_id is None:
        raise HTTPException(status_code=400, detail="Not found age group")
    athlete = Athlete(
        first_name=data.first_name,
        last_name=data.last_name,
        team_id=data.team_id,
        sex=data.sex,
        birth_year=data.birth_year,
        age_group_id=age_group_id,
    )
    db.add(athlete)
    await db.commit()
    await db.refresh(athlete)
    return athlete


@router.get("/", response_model=List[AthleteOut])
async def list_athletes(
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Athlete))
    athletes = res.scalars().all()
    return athletes


@router.get("/{athlete_id}", response_model=AthleteOut)
async def get_athlete(
    athlete_id: int,
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Athlete).where(Athlete.id == athlete_id)
    )
    athlete = res.scalar_one_or_none()
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found")
    return athlete


@router.put("/{athlete_id}", response_model=AthleteOut)
async def update_athlete(
    athlete_id: int,
    data: AthleteUpdate,
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Athlete).where(Athlete.id == athlete_id))
    athlete = res.scalar_one_or_none()
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found")

    payload = data.dict(exclude_unset=True)

    # если изменили год рождения — пересчитать age_group_id
    if "birth_year" in payload:
        birth_year = payload["birth_year"]
        current_year = datetime.now().year
        age = current_year - birth_year
        age_group_id = ResultsConfig.get_age_group_by_age(age)
        if age_group_id is None:
            raise HTTPException(status_code=400, detail="Не удалось определить возрастную группу")
        athlete.age_group_id = age_group_id
        athlete.birth_year = birth_year

        # убрать, чтобы цикл ниже не перезаписал
        payload.pop("birth_year")

    # остальные поля
    for field, value in payload.items():
        setattr(athlete, field, value)

    await db.commit()
    await db.refresh(athlete)
    return athlete


@router.delete("/{athlete_id}")
async def delete_athlete(
    athlete_id: int,
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Athlete).where(Athlete.id == athlete_id)
    )
    athlete = res.scalar_one_or_none()
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found")

    await db.delete(athlete)
    await db.commit()
    return {"status": "ok"}


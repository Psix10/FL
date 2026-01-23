from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config.database import get_db  # твоя зависимость
from app.models.regsport_athlete import RegsportAthlete
from app.results.schemas import RegsportAthleteOut
from app.results.services import import_regsport_athletes
from app.results.schemas import DisciplineBulkCreateRequest
from app.models.tournament import Discipline

router = APIRouter(prefix="/api/regsport", tags=["regsport"])


@router.post("/import", response_model=dict)
async def trigger_import(db: AsyncSession = Depends(get_db)):
    try:
        count = await import_regsport_athletes(db)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"status": "ok", "imported": count}


@router.get("/athletes", response_model=list[RegsportAthleteOut])
async def list_regsport_athletes(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(RegsportAthlete))
    return res.scalars().all()



@router.post("/bulk-create")
async def bulk_create_disciplines(
    payload: DisciplineBulkCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    created = []

    for item in payload.disciplines:
        d = Discipline(
            name=item.name,
            distance=item.distance,
            description=item.description,
            is_relay=item.is_relay,
            is_team_event=item.is_team_event,
        )
        db.add(d)
        created.append(d)

    await db.commit()
    # чтобы появились id
    for d in created:
        await db.refresh(d)

    return [
        {
            "id": d.id,
            "name": d.name,
            "distance": d.distance,
            "is_relay": d.is_relay,
            "is_team_event": d.is_team_event,
        }
        for d in created
    ]
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.config.database import get_db
from app.models.entry import Entry
from app.models.athlete import Athlete


router = APIRouter(
    prefix="/heats",
    tags=["heats"],
)


def build_lane_pattern(lanes_per_heat: int) -> list[int]:
    """
    Строит порядок дорожек от сильнейшего к слабейшему:
    центр -> соседняя справа -> соседняя слева -> дальше к краям.
    Работает для любого количества дорожек (6, 8 и т.д.).
    """
    center_left = lanes_per_heat // 2
    center_right = center_left + 1

    order: list[int] = []
    used: set[int] = set()

    # сначала две центральные
    for lane in (center_left, center_right):
        if 1 <= lane <= lanes_per_heat and lane not in used:
            order.append(lane)
            used.add(lane)

    offset = 1
    while len(order) < lanes_per_heat:
        left = center_left - offset
        right = center_right + offset

        if 1 <= left <= lanes_per_heat and left not in used:
            order.append(left)
            used.add(left)
        if 1 <= right <= lanes_per_heat and right not in used:
            order.append(right)
            used.add(right)

        offset += 1

    return order


def get_lane_order(num_swimmers: int, lanes_per_heat: int) -> list[int]:
    """
    Возвращает первые num_swimmers дорожек из общего паттерна.
    """
    full_pattern = build_lane_pattern(lanes_per_heat)
    return full_pattern[:num_swimmers]


@router.post("/discipline/{discipline_id}/seed")
async def seed_heats_for_discipline(
    tournament_id: int,
    discipline_id: int,
    age_group_id: int = Query(...),
    lanes_per_heat: int = Query(6, ge=1),
    db: AsyncSession = Depends(get_db),
):
    """
    Распределяет заявки по заплывам и дорожкам.

    - заплывы от слабейшего к сильнейшему;
    - участники без заявочного времени → в самый слабый заплыв;
    - внутри заплыва быстрые в центре, медленные по краям.
    """
    stmt = (
        select(Entry, Athlete)
        .join(Athlete, Athlete.id == Entry.athlete_id)
        .where(Entry.tournament_id == tournament_id)
        .where(Entry.discipline_id == discipline_id)
        .where(Entry.age_group_id == age_group_id)
    )
    res = await db.execute(stmt)
    rows: List[tuple[Entry, Athlete]] = res.all()

    if not rows:
        raise HTTPException(status_code=404, detail="No entries for this discipline/age group")

    # разделяем с временем и без
    with_time: List[tuple[Entry, Athlete]] = []
    without_time: List[tuple[Entry, Athlete]] = []

    for entry, athlete in rows:
        # предполагаем, что есть entry.seed_time_ms (int | None)
        seed_time = getattr(entry, "seed_time_ms", None)
        if seed_time is None:
            without_time.append((entry, athlete))
        else:
            with_time.append((entry, athlete))

    # сортируем: от самого медленного к самому быстрому
    with_time.sort(key=lambda ea: getattr(ea[0], "seed_time_ms"))

    # слабейший заплыв = все без времени + самые медленные
    ordered: List[tuple[Entry, Athlete]] = without_time + with_time

    # сколько будет заплывов
    total = len(ordered)
    per_heat = lanes_per_heat
    num_heats = (total + per_heat - 1) // per_heat

    # формируем заплывы от слабейшего к сильнейшему
    heats: List[List[tuple[Entry, Athlete]]] = []
    for i in range(num_heats):
        start = i * per_heat
        end = min(start + per_heat, total)
        heats.append(ordered[start:end])

    # теперь перенумеруем заплывы от 1 до N (1 – слабейший, N – сильнейший)
    # внутри каждого раскладываем по дорожкам с центром
    heat_id = 1
    for heat_entries in heats:
        n = len(heat_entries)
        lane_order = get_lane_order(n, lanes_per_heat)
        for (entry, _athlete), lane in zip(heat_entries, lane_order):
            entry.heat_id = heat_id
            entry.lane = lane
        heat_id += 1

    await db.commit()

    # удобный вывод
    out_heats: dict[int, list[dict]] = {}
    for entry, athlete in ordered:
        out_heats.setdefault(entry.heat_id, []).append(
            {
                "entry_id": entry.id,
                "heat_id": entry.heat_id,
                "lane": entry.lane,
                "athlete_id": athlete.id,
                "athlete_name": f"{athlete.last_name} {athlete.first_name}",
                # "seed_time_ms": getattr(entry, "seed_time_ms", None),
            }
        )

    return {
        "tournament_id": tournament_id,
        "discipline_id": discipline_id,
        "age_group_id": age_group_id,
        "lanes_per_heat": lanes_per_heat,
        "heats": [
            {
                "heat_id": hid,
                "entries": sorted(items, key=lambda x: x["lane"]),
            }
            for hid, items in sorted(out_heats.items(), key=lambda x: x[0])
        ],
    }

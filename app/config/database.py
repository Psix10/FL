"""
Асинхронное подключение к PostgreSQL с SQLAlchemy.
"""

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:password@localhost:5432/tournament_results"
)

engine = create_async_engine(
    DATABASE_URL,
    echo=True,
    future=True,
    pool_size=20,
    max_overflow=0,
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Базовый класс для моделей."""
    pass


async def get_db() -> AsyncSession:
    """Dependency для получения сессии БД."""
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Создаёт все таблицы."""
    # Импортируем все модели ДО создания таблиц
    from app.models.tournament import Tournament, Discipline, AgeGroup
    from app.models.athlete import Team, Athlete
    from app.models.judge import Judge
    from app.models.entry import Entry
    from app.models.result import Result, FinalStandings, ResultAuditLog
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """Закрывает подключение к БД."""
    await engine.dispose()

"""
Асинхронное FastAPI приложение для системы результатов.
Версия: 2.0
"""

from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request
from fastapi.templating import Jinja2Templates
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import uvicorn
import os

from app.config.database import init_db, close_db
from app.api.results_routes import router as results_router
from app.api.athletes_routes import router as athletes_router
from app.api.entries_routes import router as entries_router
from app.api.heats_routes import router as heats_router
from app.api.reg import router as regsport_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Инициализирую БД...")
    await init_db()
    print("✅ БД готова!")
    
    yield
    
    # Shutdown
    print("🛑 Закрываю подключение...")
    await close_db()
    print("✅ Отключено!")


app = FastAPI(
    title="Tournament Results System",
    description="Асинхронная система для результатов спортивных соревнований",
    version="2.0",
    lifespan=lifespan
)

# Подключаем роуты API
app.include_router(results_router, prefix="/api")
app.include_router(athletes_router, prefix="/api")
app.include_router(entries_router, prefix="/api")
app.include_router(heats_router, prefix="/api")
app.include_router(regsport_router)

# Статические файлы
if os.path.exists("app/static"):
    app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/")
async def root():
    """Главная страница (дашборд)."""
    return FileResponse("app/static/index.html")

@app.get("/health")
async def health():
    """Проверка здоровья приложения."""
    return {
        "status": "ok",
        "version": "2.0",
        "async": True,
        "message": "Tournament Results System is running"
    }

templates = Jinja2Templates(directory="app/templates")

@app.get("/timing")
async def timing_page(request: Request):
    return templates.TemplateResponse("timing.html", {"request": request})

@app.get("/standings")
async def standings_page(request: Request):
    """Страница личного и командного зачёта."""
    return templates.TemplateResponse("standings.html", {"request": request})

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

from fastapi import FastAPI
from auth import auth_router
from items import items_router
from database import Base, engine
from common.cache.cache_service import cache_service

# Создаем таблицы в БД
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="SPA Salon API",
    description="API для SPA-салона с кешированием в Redis",
    version="1.0.0"
)

# Подключаем роутеры
app.include_router(auth_router.router)
app.include_router(items_router.router)


@app.get("/")
async def root():
    return {
        "message": "SPA Salon API",
        "redis_available": cache_service.is_available(),
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "redis": cache_service.is_available()
    }
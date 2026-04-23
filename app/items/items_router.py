from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional

from database import get_db
from schemas import ServiceCreate, ServiceUpdate, ServiceResponse
from items.items_service import ItemsService
from dependencies import get_current_user, get_current_admin_user
from models import User

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("/")
async def get_services(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Получение списка услуг (с кешированием)"""
    service = ItemsService(db)
    return await service.get_services(page, limit, category)


@router.get("/{service_id}", response_model=ServiceResponse)
async def get_service(
    service_id: int,
    db: Session = Depends(get_db)
):
    """Получение услуги по ID (с кешированием)"""
    service = ItemsService(db)
    result = await service.get_service(service_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found"
        )
    return result


@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
async def create_service(
    service_data: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """Создание новой услуги (только для админов)"""
    service = ItemsService(db)
    return await service.create_service(service_data)


@router.put("/{service_id}", response_model=ServiceResponse)
async def update_service(
    service_id: int,
    service_data: ServiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """Обновление услуги (только для админов)"""
    service = ItemsService(db)
    result = await service.update_service(service_id, service_data)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found"
        )
    return result


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """Удаление услуги (только для админов)"""
    service = ItemsService(db)
    deleted = await service.delete_service(service_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found"
        )
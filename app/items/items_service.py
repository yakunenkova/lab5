from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from math import ceil

from models import Service
from schemas import ServiceCreate, ServiceUpdate, ServiceResponse
from common.cache.cache_service import cache_service


class ItemsService:
    """Сервис для работы с услугами с кешированием"""

    def __init__(self, db: Session):
        self.db = db

    async def get_services(self, page: int, limit: int, category: Optional[str] = None) -> Dict[str, Any]:
        cache_key = f"spa:services:list:p{page}:l{limit}"
        if category:
            cache_key += f":cat{category}"

        cached = await cache_service.get(cache_key)
        if cached:
            return cached

        query = self.db.query(Service).filter(Service.is_active == True)
        if category:
            query = query.filter(Service.category == category)

        total = query.count()
        offset = (page - 1) * limit
        services = query.offset(offset).limit(limit).all()

        result = {
            "items": [ServiceResponse.model_validate(s).model_dump() for s in services],
            "total": total,
            "page": page,
            "limit": limit,
            "pages": ceil(total / limit) if total > 0 else 0
        }

        await cache_service.set(cache_key, result)

        return result

    async def get_service(self, service_id: int) -> Optional[ServiceResponse]:
        cache_key = f"spa:services:item:{service_id}"

        cached = await cache_service.get(cache_key)
        if cached:
            return ServiceResponse(**cached)

        service = self.db.query(Service).filter(Service.id == service_id).first()
        if not service:
            return None

        result = ServiceResponse.model_validate(service)
        await cache_service.set(cache_key, result.model_dump())

        return result

    async def create_service(self, service_data: ServiceCreate) -> ServiceResponse:
        db_service = Service(**service_data.model_dump())
        self.db.add(db_service)
        self.db.commit()
        self.db.refresh(db_service)

        await self._invalidate_services_lists()

        return ServiceResponse.model_validate(db_service)

    async def update_service(self, service_id: int, service_data: ServiceUpdate) -> Optional[ServiceResponse]:
        service = self.db.query(Service).filter(Service.id == service_id).first()
        if not service:
            return None

        update_data = service_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(service, field, value)

        self.db.commit()
        self.db.refresh(service)

        await self._invalidate_service_cache(service_id)

        return ServiceResponse.model_validate(service)

    async def delete_service(self, service_id: int) -> bool:
        service = self.db.query(Service).filter(Service.id == service_id).first()
        if not service:
            return False

        service.is_active = False
        self.db.commit()

        await self._invalidate_service_cache(service_id)

        return True

    async def _invalidate_services_lists(self):
        await cache_service.delete_pattern("spa:services:list:*")

    async def _invalidate_service_cache(self, service_id: int):
        await cache_service.delete(f"spa:services:item:{service_id}")
        await self._invalidate_services_lists()
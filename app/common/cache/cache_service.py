import redis
import json
import logging
from typing import Optional, Any
from config import config

logger = logging.getLogger(__name__)


class CacheService:
    """Сервис для работы с Redis кешем"""

    def __init__(self):
        self.client = None
        self._connect()

    def _connect(self):
        try:
            self.client = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                password=config.REDIS_PASSWORD if config.REDIS_PASSWORD else None,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            self.client.ping()
            logger.info(f"Connected to Redis at {config.REDIS_HOST}:{config.REDIS_PORT}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.client = None

    def is_available(self) -> bool:
        if not self.client:
            return False
        try:
            self.client.ping()
            return True
        except:
            return False

    def _make_key(self, prefix: str, *parts) -> str:
        key_parts = ["spa", prefix] + [str(part) for part in parts]
        return ":".join(key_parts)

    async def get(self, key: str) -> Optional[Any]:
        if not self.is_available():
            return None
        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None

    async def set(self, key: str, value: Any, ttl: int = None) -> bool:
        if not self.is_available():
            return False
        try:
            serialized = json.dumps(value, default=str)
            if ttl:
                self.client.setex(key, ttl, serialized)
            else:
                self.client.set(key, serialized)
            return True
        except Exception as e:
            logger.error(f"Redis set error: {e}")
            return False

    async def delete(self, key: str) -> bool:
        if not self.is_available():
            return False
        try:
            self.client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False

    async def delete_pattern(self, pattern: str) -> int:
        if not self.is_available():
            return 0
        try:
            keys = self.client.keys(pattern)
            if keys:
                return self.client.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Redis delete_pattern error: {e}")
            return 0

    # Методы для кеширования услуг
    async def cache_services_list(self, page: int, limit: int, data: Any) -> bool:
        key = self._make_key("services", "list", f"p{page}", f"l{limit}")
        return await self.set(key, data, config.CACHE_TTL_DEFAULT)

    async def get_cached_services_list(self, page: int, limit: int) -> Optional[Any]:
        key = self._make_key("services", "list", f"p{page}", f"l{limit}")
        return await self.get(key)

    async def invalidate_services_lists(self) -> int:
        pattern = self._make_key("services", "list", "*")
        return await self.delete_pattern(pattern)

    async def cache_service_item(self, service_id: int, data: Any) -> bool:
        key = self._make_key("services", "item", str(service_id))
        return await self.set(key, data, config.CACHE_TTL_DEFAULT)

    async def get_cached_service_item(self, service_id: int) -> Optional[Any]:
        key = self._make_key("services", "item", str(service_id))
        return await self.get(key)

    async def invalidate_service_item(self, service_id: int) -> bool:
        key = self._make_key("services", "item", str(service_id))
        return await self.delete(key)

    # Методы для кеширования пользователей
    async def cache_user_profile(self, user_id: int, data: Any) -> bool:
        key = self._make_key("users", "profile", str(user_id))
        return await self.set(key, data, config.CACHE_TTL_DEFAULT)

    async def get_cached_user_profile(self, user_id: int) -> Optional[Any]:
        key = self._make_key("users", "profile", str(user_id))
        return await self.get(key)

    async def invalidate_user_profile(self, user_id: int) -> bool:
        key = self._make_key("users", "profile", str(user_id))
        return await self.delete(key)

    # Методы для JTI токенов
    async def store_access_token_jti(self, user_id: int, jti: str, ttl: int = None) -> bool:
        key = self._make_key("auth", "access", str(user_id), jti)
        return await self.set(key, {"user_id": user_id, "status": "active"}, ttl)

    async def check_access_token_jti(self, user_id: int, jti: str) -> bool:
        key = self._make_key("auth", "access", str(user_id), jti)
        value = await self.get(key)
        return value is not None

    async def revoke_access_token_jti(self, user_id: int, jti: str) -> bool:
        key = self._make_key("auth", "access", str(user_id), jti)
        return await self.delete(key)

    async def revoke_all_user_access_tokens(self, user_id: int) -> int:
        pattern = self._make_key("auth", "access", str(user_id), "*")
        return await self.delete_pattern(pattern)


cache_service = CacheService()
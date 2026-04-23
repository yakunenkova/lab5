# SPA Salon API с кешированием Redis

API для SPA-салона с реализацией кеширования данных и управления сессиями через Redis.

## Технологии

- **FastAPI** - веб-фреймворк
- **PostgreSQL 16** - база данных
- **Redis 7** - кеш-хранилище
- **Docker / Docker Compose** - контейнеризация
- **JWT** - аутентификация

## Функциональность

- Регистрация и аутентификация пользователей (JWT)
- CRUD операции для услуг SPA-салона
- Кеширование GET запросов в Redis с TTL
- Инвалидация кеша при создании/изменении/удалении услуг
- Хранение JTI токенов в Redis для отзыва доступа
- Logout (мгновенный отзыв токена)

## Запуск проекта

### 1. Клонировать репозиторий
```bash
git clone https://github.com/yakunenkova/lab5.git
cd lab5
```
### 2. Настроить переменные окружения
# Конфигурация .env
```env
# Database
DB_HOST=postgres
DB_PORT=5432
DB_USER=spa_user
DB_PASSWORD=spa_secure_password
DB_NAME=spa_salon

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=redis_secure_password

# JWT
JWT_SECRET_KEY=your_jwt_secret_key
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# Cache
CACHE_TTL_DEFAULT=300
```
### 3. Запустить через Docker Compose
```bash
docker-compose up --build
```
### 3.1. Проверить здоровье контейнеров
```bash
docker ps
```

### 4. Открыть Swagger документацию
# Swagger UI
API документация доступна по адресу:
http://localhost:8000/docs

## API Эндпоинты

| Метод | Эндпоинт | Описание | Авторизация |
|-------|----------|----------|-------------|
| POST | `/auth/register` | Регистрация | Нет |
| POST | `/auth/login` | Вход (получение токенов) | Нет |
| POST | `/auth/refresh` | Обновление access токена | Нет |
| POST | `/auth/logout` | Выход (отзыв токена) | Да |
| GET | `/services` | Список услуг (с кешем) | Нет |
| GET | `/services/{id}` | Услуга по ID (с кешем) | Нет |
| POST | `/services` | Создание услуги | Да (Admin) |
| PUT | `/services/{id}` | Обновление услуги | Да (Admin) |
| DELETE | `/services/{id}` | Удаление услуги | Да (Admin) |
| GET | `/health` | Проверка здоровья | Нет |

## Проверка работы кеша в Redis

### Подключение
```bash
docker exec -it spa_salon_redis redis-cli --pass redis_secure_password_change_in_prod_2024
```
## Полезные команды Redis

```redis
# Показать все ключи
KEYS spa:*

# Получить значение ключа кеша
GET spa:services:list:p1:l10

# Проверить TTL ключа
TTL spa:services:list:p1:l10

# Посмотреть JTI токены
KEYS spa:auth:access:*

# Выход
exit
```
## Ожидаемые результаты

| Команда | Ожидаемый результат |
|---------|---------------------|
| `KEYS spa:*` | Ключ `spa:services:list:p1:l10` и JTI токены |
| `GET spa:services:list:p1:l10` | JSON с данными услуг |
| `TTL spa:services:list:p1:l10` | Число (например, 282) - секунды до удаления |
| `KEYS spa:auth:access:*` | Список JTI токенов пользователей |

## Тестирование API в Postman

### 1. Регистрация пользователя

**Method:** `POST`
**URL:** `http://localhost:8000/auth/register`
**Headers:** `Content-Type: application/json`
**Body (raw JSON):**

```json
{
  "email": "admin@spa.com",
  "username": "admin",
  "full_name": "Admin User",
  "phone": "+79991234567",
  "password": "admin123"
}
```
## 2. Логин (получение токенов)

**Method:** `POST`
**URL:** `http://localhost:8000/auth/login`
**Headers:** `Content-Type: application/json`
**Body (raw JSON):**

```json
{
  "username": "admin",
  "password": "admin123"
}
```
### 3. Авторизация в Postman

1. Перейдите на вкладку **Authorization**
2. **Type:** `Bearer Token`
3. **Token:** вставьте `access_token` из ответа логина
4. 
## 4. Создание услуги

**Method:** `POST`
**URL:** `http://localhost:8000/services`
**Headers:** 
- `Content-Type: application/json`
**Authorization:** `Bearer Token` (ваш токен)

**Body (raw JSON):**

```json
{
  "name": "Массаж спины",
  "description": "Расслабляющий массаж",
  "duration_minutes": 60,
  "price": 2500,
  "category": "massage"
}
```
## 5. Получение списка услуг (проверка кеша)

**Method:** `GET`
**URL:** `http://localhost:8000/services?page=1&limit=10`

**Выполните два раза:**

| Запрос | Источник данных | Скорость |
|--------|-----------------|----------|
| 1-й раз | База данных (Cache Miss) | Медленнее |
| 2-й раз | Redis кеш (Cache Hit) | Быстрее |

> **Ожидаемый результат:** Второй запрос должен выполниться значительно быстрее первого

## 6. Создание второй услуги

**Method:** `POST`
**URL:** `http://localhost:8000/services`
**Headers:**
- `Content-Type: application/json`
**Authorization:** `Bearer Token` (ваш токен)
**Body (raw JSON):**

```json
{
  "name": "Тайский массаж",
  "description": "Традиционный тайский массаж",
  "duration_minutes": 90,
  "price": 3500,
  "category": "massage"
}
```
## 7. Логаут (выход из системы)

**Method:** `POST`
**URL:** `http://localhost:8000/auth/logout?refresh_token=ВАШ_REFRESH_TOKEN`
**Authorization:** `Bearer Token` (ваш access_token)
**Body:** `none`

> **Ожидаемый ответ:** `204 No Content`

## 8. Проверка отозванного токена

**Method:** `GET`
**URL:** `http://localhost:8000/services?page=1&limit=10`
**Authorization:** `Bearer Token` (старый токен, который был отозван при логауте)
**Ожидаемый ответ:** `401 Unauthorized`

```json
{
  "detail": "Invalid or revoked token"
}
```

### Остановка проекта
```bash
docker-compose down -v
```
**Выполнила:** Якуненкова Полина

**Группа:** 020303-АИСа-о23
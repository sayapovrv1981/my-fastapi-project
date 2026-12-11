# my-fastapi-project

Два микросервиса на FastAPI с хранением данных в SQLite и упаковкой в Docker-контейнеры
с именованными томами для сохранения данных.

- GitHub: https://github.com/sayapovrv1981/my-fastapi-project
- Docker Hub: https://hub.docker.com/r/sayapovrv1981/todo-service, https://hub.docker.com/r/sayapovrv1981/shorturl-service

| Сервис | Директория | Порт (host) | Том | Swagger UI |
|---|---|---|---|---|
| ToDo | `todo_app/` | 8000 | `todo_data` | http://localhost:8000/docs |
| Short URL | `shorturl_app/` | 8001 | `shorturl_data` | http://localhost:8001/docs |

## Возможности

**ToDo-сервис** (`todo_app/main.py`)

- `POST /items` — создать задачу (`title`, `description?`, `completed=false`), ответ `201`
- `GET /items` — список всех задач
- `GET /items/{item_id}` — задача по ID
- `PUT /items/{item_id}` — обновить задачу
- `DELETE /items/{item_id}` — удалить задачу, ответ `204`

**Сервис сокращения URL** (`shorturl_app/main.py`)

- `POST /shorten` — `{"url": "https://..."}` → короткая ссылка (`short_id`, `short_url`, `full_url`)
- `GET /{short_id}` — редирект (307) на полный URL, счётчик переходов увеличивается
- `GET /stats/{short_id}` — JSON с полным URL, датой создания и числом переходов

## Структура репозитория

```
my-fastapi-project/
├── README.md
├── .gitignore
├── todo_app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py
└── shorturl_app/
    ├── Dockerfile
    ├── requirements.txt
    └── main.py
```

## Запуск через Docker

Создать именованные тома:

```bash
docker volume create todo_data
docker volume create shorturl_data
```

Собрать образы:

```bash
docker build -t todo-service:latest todo_app/
docker build -t shorturl-service:latest shorturl_app/
```

Запустить контейнеры:

```bash
docker run -d -p 8000:80 -v todo_data:/app/data --name todo-service todo-service:latest
docker run -d -p 8001:80 -v shorturl_data:/app/data --name shorturl-service shorturl-service:latest
```

Данные лежат в `/app/data` внутри контейнера и переживают перезапуск, потому что `/app/data`
подключён именованным томом.

## Запуск локально без Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r todo_app/requirements.txt      # или shorturl_app/requirements.txt

cd todo_app && uvicorn main:app --reload --port 8000
cd shorturl_app && uvicorn main:app --reload --port 8001
```

Каталог с базой задаётся переменной `DATA_DIR`. В Docker это `/app/data` (том), задаётся через
`ENV` в Dockerfile. Локально по умолчанию база создаётся в папке `data/` рядом с `main.py`
(она в `.gitignore`); путь можно переопределить:

```bash
DATA_DIR=/tmp/todo uvicorn main:app --port 8000
```

## Примеры запросов

ToDo:

```bash
curl -X POST http://localhost:8000/items \
  -H 'Content-Type: application/json' \
  -d '{"title": "Позвонить маме", "description": "Вечером"}'

curl http://localhost:8000/items
curl http://localhost:8000/items/1
curl -X PUT http://localhost:8000/items/1 \
  -H 'Content-Type: application/json' \
  -d '{"title": "Позвонить маме", "completed": true}'
curl -X DELETE http://localhost:8000/items/1
```

Short URL:

```bash
curl -X POST http://localhost:8001/shorten \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com/very/long/path?with=query"}'

curl -i http://localhost:8001/<short_id>            # редирект
curl http://localhost:8001/stats/<short_id>        # статистика
```

## Проверка сохранения данных

```bash
docker restart todo-service shorturl-service
curl http://localhost:8000/items          # задачи на месте
curl http://localhost:8001/stats/<id>     # ссылки на месте
```

## Публикация на Docker Hub

Опубликованные образы:

- https://hub.docker.com/r/sayapovrv1981/todo-service
- https://hub.docker.com/r/sayapovrv1981/shorturl-service

Команды публикации:

```bash
docker login
docker tag todo-service:latest    <логин>/todo-service:latest
docker tag shorturl-service:latest <логин>/shorturl-service:latest
docker push <логин>/todo-service:latest
docker push <логин>/shorturl-service:latest
```

Запуск опубликованных образов на любом хосте с доступом к Docker Hub:

```bash
docker volume create todo_data
docker volume create shorturl_data
docker run -d -p 8000:80 -v todo_data:/app/data sayapovrv1981/todo-service:latest
docker run -d -p 8001:80 -v shorturl_data:/app/data sayapovrv1981/shorturl-service:latest
```

## Требования

- Docker Desktop 4.x (проверено на macOS 15, Apple Silicon)
- Python 3.10+ для запуска без Docker

"""Сервис сокращения URL: создаёт короткие ссылки, редиректит и отдаёт статистику.

Данные (short_id -> full_url) хранятся в SQLite.
"""

import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator

# В контейнере DATA_DIR задаётся через ENV (/app/data, том), локально — папка data рядом с main.py
DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DATA_DIR = os.getenv("DATA_DIR", DEFAULT_DATA_DIR)
DB_PATH = os.path.join(DATA_DIR, "shorturl.db")
SHORT_ID_LENGTH = 7
ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    """Подключение к SQLite с гарантированным закрытием и коммитом."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                short_id TEXT PRIMARY KEY,
                full_url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                clicks INTEGER NOT NULL DEFAULT 0
            )
            """
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Short URL Service",
    description="Сокращение длинных URL, редирект по короткому id и статистика переходов.",
    version="1.0.0",
    lifespan=lifespan,
)


class ShortenRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL должен начинаться с http:// или https:// и содержать домен")
        return v


class ShortenResponse(BaseModel):
    short_id: str
    short_url: str
    full_url: str
    created_at: str


class UrlStats(BaseModel):
    short_id: str
    full_url: str
    created_at: str
    clicks: int


def generate_short_id(conn: sqlite3.Connection) -> str:
    """Случайный короткий идентификатор, уникальный в пределах таблицы."""
    while True:
        candidate = "".join(secrets.choice(ALPHABET) for _ in range(SHORT_ID_LENGTH))
        exists = conn.execute(
            "SELECT 1 FROM urls WHERE short_id = ?", (candidate,)
        ).fetchone()
        if exists is None:
            return candidate


def build_short_url(request: Request, short_id: str) -> str:
    """Полный адрес короткой ссылки: BASE_URL, если задан, иначе — хост запроса."""
    configured = os.getenv("BASE_URL", "").rstrip("/")
    if configured:
        return f"{configured}/{short_id}"
    return f"{str(request.base_url).rstrip('/')}/{short_id}"


@app.get("/", tags=["meta"])
def root() -> dict:
    return {"service": "shorturl", "docs": "/docs", "data": DB_PATH}


@app.post("/shorten", response_model=ShortenResponse, status_code=201, tags=["shorten"])
def shorten(request: Request, payload: ShortenRequest) -> ShortenResponse:
    created_at = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        short_id = generate_short_id(conn)
        conn.execute(
            "INSERT INTO urls (short_id, full_url, created_at) VALUES (?, ?, ?)",
            (short_id, payload.url, created_at),
        )
    return ShortenResponse(
        short_id=short_id,
        short_url=build_short_url(request, short_id),
        full_url=payload.url,
        created_at=created_at,
    )


@app.get("/stats/{short_id}", response_model=UrlStats, tags=["shorten"])
def stats(short_id: str) -> UrlStats:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM urls WHERE short_id = ?", (short_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Короткая ссылка не найдена")
    return UrlStats(**dict(row))


@app.get("/{short_id}", tags=["shorten"])
def redirect(short_id: str) -> RedirectResponse:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM urls WHERE short_id = ?", (short_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Короткая ссылка не найдена")
        conn.execute(
            "UPDATE urls SET clicks = clicks + 1 WHERE short_id = ?", (short_id,)
        )
    return RedirectResponse(url=row["full_url"], status_code=307)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=80)

"""ToDo-сервис: CRUD для списка задач с хранением в SQLite."""

import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from typing import Iterator, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# В контейнере DATA_DIR задаётся через ENV (/app/data, том), локально — папка data рядом с main.py
DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DATA_DIR = os.getenv("DATA_DIR", DEFAULT_DATA_DIR)
DB_PATH = os.path.join(DATA_DIR, "todo.db")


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
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0
            )
            """
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ToDo Service",
    description="CRUD-операции над задачами. Данные хранятся в SQLite.",
    version="1.0.0",
    lifespan=lifespan,
)


class ItemBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    completed: bool = False


class ItemCreate(ItemBase):
    pass


class ItemUpdate(ItemBase):
    pass


class Item(ItemBase):
    id: int

    model_config = {"from_attributes": True}


@app.get("/", tags=["meta"])
def root() -> dict:
    return {"service": "todo", "docs": "/docs", "data": DB_PATH}


@app.post("/items", response_model=Item, status_code=201, tags=["items"])
def create_item(item: ItemCreate) -> Item:
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO items (title, description, completed) VALUES (?, ?, ?)",
            (item.title, item.description, int(item.completed)),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM items WHERE id = ?", (new_id,)).fetchone()
    return Item(**dict(row))


@app.get("/items", response_model=list[Item], tags=["items"])
def list_items() -> list[Item]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM items ORDER BY id").fetchall()
    return [Item(**dict(r)) for r in rows]


@app.get("/items/{item_id}", response_model=Item, tags=["items"])
def get_item(item_id: int) -> Item:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return Item(**dict(row))


@app.put("/items/{item_id}", response_model=Item, tags=["items"])
def update_item(item_id: int, item: ItemUpdate) -> Item:
    with get_db() as conn:
        exists = conn.execute("SELECT 1 FROM items WHERE id = ?", (item_id,)).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail="Задача не найдена")
        conn.execute(
            "UPDATE items SET title = ?, description = ?, completed = ? WHERE id = ?",
            (item.title, item.description, int(item.completed), item_id),
        )
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return Item(**dict(row))


@app.delete("/items/{item_id}", status_code=204, tags=["items"])
def delete_item(item_id: int) -> None:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Задача не найдена")
    return None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=80)

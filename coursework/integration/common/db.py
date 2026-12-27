"""Database helpers: engine factory, schema creation, dialect-aware upsert."""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Connection


def make_engine(database_url: str) -> Engine:
    kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(database_url, **kwargs)


def ping(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def upsert(
    conn: Connection,
    model: Any,
    rows: Sequence[dict[str, Any]],
    index_elements: Sequence[str],
    update_columns: Sequence[str] | None = None,
) -> int:
    """Insert rows; on conflict update the listed columns (all non-key by default)."""
    if not rows:
        return 0
    table = model.__table__
    keys = set(index_elements)
    if update_columns is None:
        update_columns = [
            c.name for c in table.columns
            if c.name not in keys and c.name not in {"created_at", "ingested_at", "registered_at", "id"}
        ]
    dialect = conn.dialect.name
    if dialect == "postgresql":
        stmt = postgresql.insert(table)
    elif dialect == "sqlite":
        stmt = sqlite.insert(table)
    else:  # pragma: no cover - only PG/SQLite are supported
        raise RuntimeError(f"Unsupported dialect: {dialect}")
    if update_columns:
        stmt = stmt.on_conflict_do_update(
            index_elements=list(index_elements),
            set_={c: stmt.excluded[c] for c in update_columns},
        )
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=list(index_elements))
    conn.execute(stmt, list(rows))
    return len(rows)


def rows_to_dicts(rows: Iterable[Any]) -> list[dict[str, Any]]:
    return [dict(r._mapping) for r in rows]

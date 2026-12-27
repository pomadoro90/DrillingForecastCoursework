#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate db/schema.sql (PostgreSQL DDL) from the SQLAlchemy canonical model."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.models import Base  # noqa: E402


def main() -> None:
    dialect = postgresql.dialect()
    chunks = [
        "-- Canonical schema of the integrated drilling forecast contour.",
        "-- Generated from integration/common/models.py by scripts/dump_schema.py.",
        "-- PostgreSQL 16; compatible with SQLAlchemy create_all().",
        "",
    ]
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect)).strip()
        ddl = re.sub(r"^CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", ddl)
        chunks.append(ddl + ";")
        chunks.append("")
        for idx in sorted(table.indexes, key=lambda i: i.name or ""):
            idx_ddl = str(CreateIndex(idx).compile(dialect=dialect)).strip()
            idx_ddl = re.sub(r"^CREATE (UNIQUE )?INDEX ", r"CREATE \1INDEX IF NOT EXISTS ", idx_ddl)
            chunks.append(idx_ddl + ";")
        chunks.append("")
    out = ROOT / "db" / "schema.sql"
    out.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8")
    print(f"Wrote {out} ({len(chunks)} chunks)")


if __name__ == "__main__":
    main()

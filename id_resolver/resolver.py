# -*- coding: utf-8 -*-
"""存储与检索模块：DuckDB 建库、索引、精确/模糊反查。"""
import os
import re
import time

import duckdb
from .etl import normalize_phone


class Resolver:
    """身份解析器：封装 DuckDB 连接、建库、精确与模糊检索。"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.con = duckdb.connect(db_path)

    @classmethod
    def build(cls, clean_csv: str, db_path: str, force: bool = False) -> "Resolver":
        if os.path.exists(db_path):
            if not force:
                return cls(db_path)
            os.remove(db_path)
        con = duckdb.connect(db_path)
        con.execute("""
            CREATE TABLE people (
                phone   VARCHAR PRIMARY KEY,
                name    VARCHAR,
                id_card VARCHAR,
                address VARCHAR,
                source  VARCHAR
            )
        """)
        con.execute(
            """
            INSERT INTO people
            SELECT phone, name, id_card, address, source
            FROM read_csv_auto(?, header=true, all_varchar=true)
            """,
            [clean_csv],
        )
        con.execute("CREATE INDEX idx_phone ON people(phone)")
        con.close()
        return cls(db_path)


    # ---- 精确检索 ----
    def lookup(self, raw_phone) -> dict | None:
        p = normalize_phone(raw_phone)
        if p is None:
            return None
        row = self.con.execute(
            "SELECT name, id_card, address, source FROM people WHERE phone = ?", [p]
        ).fetchone()
        if row is None:
            return None
        return {"phone": p, "name": row[0], "id_card": row[1],
                "address": row[2], "source": row[3]}

    # ---- 模糊检索 ----
    def lookup_by_prefix(self, prefix: str, limit: int = 20) -> list[dict]:
        """手机号号段前缀匹配（如 '138' 返回所有 138 号段）。"""
        prefix = re.sub(r"\D", "", str(prefix or ""))
        if not prefix:
            return []
        rows = self.con.execute(
            "SELECT phone, name, id_card, address, source FROM people "
            "WHERE phone LIKE ? ORDER BY phone LIMIT ?",
            [prefix + "%", limit],
        ).fetchall()
        return [{"phone": r[0], "name": r[1], "id_card": r[2],
                 "address": r[3], "source": r[4]} for r in rows]

    def lookup_by_name(self, name: str, limit: int = 20) -> list[dict]:
        """姓名模糊匹配（LIKE 子串）。"""
        name = (name or "").strip()
        if not name:
            return []
        # 转义 LIKE 通配符，避免用户输入的 % / _ 被当作通配符
        escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        rows = self.con.execute(
            "SELECT phone, name, id_card, address, source FROM people "
            "WHERE name LIKE ? ESCAPE '\\' ORDER BY name LIMIT ?",
            [f"%{escaped}%", limit],
        ).fetchall()
        return [{"phone": r[0], "name": r[1], "id_card": r[2],
                 "address": r[3], "source": r[4]} for r in rows]

    def count(self) -> int:
        return self.con.execute("SELECT COUNT(*) FROM people").fetchone()[0]

    def close(self):
        self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
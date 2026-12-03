# -*- coding: utf-8 -*-
"""CLI 入口（Typer + Rich）：喂手机号/号段/姓名，反查身份信息。"""
import os

import typer
from rich.console import Console
from rich.table import Table

from .resolver import Resolver

app = typer.Typer(help="id-resolver —— 多源异构身份数据 ETL 与泄露自查检索")
console = Console()

DB = "data/sgk.duckdb"


@app.command()
def lookup(phone: str):
    """精确反查：喂手机号，返回姓名/身份证/住址。"""
    if not os.path.exists(DB):
        console.print(f"[red]数据库不存在: {DB}[/red]")
        return
    with Resolver(DB) as resolver:
        r = resolver.lookup(phone)
        if r is None:
            console.print(f"[red]未命中: {phone}[/red]")
            return
        t = Table(title=f"查询结果: {r['phone']}")
        for k, label in [("name", "姓名"), ("id_card", "身份证"), ("address", "住址"), ("source", "来源")]:
            t.add_row(label, r[k] or "(缺)")
        console.print(t)


@app.command()
def prefix(prefix: str, limit: int = 20):
    """号段模糊：按手机号前缀匹配。"""
    if not os.path.exists(DB):
        console.print(f"[red]数据库不存在: {DB}[/red]")
        return
    with Resolver(DB) as resolver:
        rows = resolver.lookup_by_prefix(prefix, limit)
        _print_rows(rows)


@app.command()
def name(name: str, limit: int = 20):
    """姓名模糊：按姓名子串匹配。"""
    if not os.path.exists(DB):
        console.print(f"[red]数据库不存在: {DB}[/red]")
        return
    with Resolver(DB) as resolver:
        rows = resolver.lookup_by_name(name, limit)
        _print_rows(rows)


def _print_rows(rows):
    if not rows:
        console.print("[red]未命中[/red]")
        return
    t = Table(title=f"命中 {len(rows)} 条")
    for c in ["phone", "name", "id_card", "address"]:
        t.add_column(c)
    for r in rows:
        t.add_row(r["phone"], r["name"] or "(缺)", r["id_card"] or "(缺)", r["address"] or "(缺)")
    console.print(t)


if __name__ == "__main__":
    app()

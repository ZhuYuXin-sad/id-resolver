# -*- coding: utf-8 -*-
"""benchmark：千万级下 全表扫描 vs 走索引 的检索耗时对比，以及 ETL 各阶段耗时/内存。"""
import os
import sys
import time
import tracemalloc

from .etl import clean
from .generator import generate
from .resolver import Resolver


def fmt_sec(s: float) -> str:
    return f"{s * 1000:.2f} ms" if s < 1 else f"{s:.2f} s"


def bench_lookup(db_path: str, queries: list[str], iters: int = 100):
    """索引 vs 无索引 对比：建一张无索引副本表 people_noidx。"""
    import duckdb
    con = duckdb.connect(db_path)
    con.execute("DROP TABLE IF EXISTS people_noidx")
    con.execute("CREATE TABLE people_noidx AS SELECT * FROM people")

    # 走索引（people 有主键）
    t0 = time.perf_counter()
    for _ in range(iters):
        for q in queries:
            con.execute("SELECT name FROM people WHERE phone = ?", [q]).fetchone()
    t_indexed = time.perf_counter() - t0

    # 无索引（people_noidx 无主键无索引）
    t0 = time.perf_counter()
    for _ in range(iters):
        for q in queries:
            con.execute("SELECT name FROM people_noidx WHERE phone = ?", [q]).fetchone()
    t_scan = time.perf_counter() - t0

    con.execute("DROP TABLE IF EXISTS people_noidx")
    con.close()
    return t_indexed, t_scan


def main():
    # 危险操作确认：benchmark 会覆盖 data/ 下的数据，需显式 --yes 才执行
    if "--yes" not in sys.argv:
        print("警告：benchmark 会覆盖 data/ 下的 raw_data.csv、clean_data.csv、sgk.duckdb。")
        print("如确认，请加 --yes 参数重跑：python -m id_resolver.benchmark 1000000 --yes")
        return

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2_000_000
    raw = "data/raw_data.csv"
    clean_csv = "data/clean_data.csv"
    db = "data/sgk.duckdb"

    os.makedirs("data", exist_ok=True)
    tracemalloc.start()
    t0 = time.perf_counter()
    generate(raw, n)
    t_gen = time.perf_counter() - t0
    _, gen_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    t0 = time.perf_counter()
    cleaned = clean(raw, clean_csv)
    t_clean = time.perf_counter() - t0

    t0 = time.perf_counter()
    Resolver.build(clean_csv, db, force=True)
    t_build = time.perf_counter() - t0

    r = Resolver(db)
    total = r.count()
    # 取 20 个真实存在的手机号做查询样本
    samples = [x[0] for x in r.con.execute("SELECT phone FROM people LIMIT 20").fetchall()]
    r.close()

    t_idx, t_scan = bench_lookup(db, samples)

    print("=" * 50)
    print("id-resolver benchmark (合成数据)")
    print("=" * 50)
    print(f"生成数据: {n} -> 清洗后 {cleaned} 条 (入库 {total})")
    print(f"生成耗时: {fmt_sec(t_gen)}  峰值内存: {gen_peak / 1e6:.1f} MB")
    print(f"清洗耗时: {fmt_sec(t_clean)}")
    print(f"建库耗时: {fmt_sec(t_build)}")
    print(f"精确检索 200 次(20 号) — 走索引: {fmt_sec(t_idx)}")
    print(f"精确检索 200 次(20 号) — 逐行扫: {fmt_sec(t_scan)}")
    if t_scan > 0:
        print(f"索引加速比: {t_scan / t_idx:.0f}x")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""索引 vs 无索引 的检索性能对比（建两张表：people 有主键索引，people_noidx 无索引）。"""
import time
import sys
import duckdb
from id_resolver.resolver import Resolver

DB = "data/sgk.duckdb"


def main():
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    con = duckdb.connect(DB)

    total = con.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    samples = [x[0] for x in con.execute(
        "SELECT phone FROM people USING SAMPLE 20").fetchall()]

    # 建一张无索引的表（复制数据，但不建主键/索引）
    con.execute("DROP TABLE IF EXISTS people_noidx")
    con.execute("CREATE TABLE people_noidx AS SELECT * FROM people")

    # 走索引（people 有主键）
    t0 = time.perf_counter()
    for _ in range(iters):
        for q in samples:
            con.execute("SELECT name FROM people WHERE phone = ?", [q]).fetchone()
    t_idx = time.perf_counter() - t0

    # 无索引（people_noidx 无主键无索引）
    t0 = time.perf_counter()
    for _ in range(iters):
        for q in samples:
            con.execute("SELECT name FROM people_noidx WHERE phone = ?", [q]).fetchone()
    t_scan = time.perf_counter() - t0

    print(f"库规模: {total:,} 条")
    print(f"查询: {len(samples)} 号 x {iters} 次")
    print(f"有主键索引: {t_idx:.3f} s  ({t_idx/iters*1000:.2f} ms/次)")
    print(f"无索引    : {t_scan:.3f} s  ({t_scan/iters*1000:.2f} ms/次)")
    print(f"索引加速比: {t_scan/t_idx:.1f}x")

    con.execute("DROP TABLE IF EXISTS people_noidx")
    con.close()


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""ETL 清洗模块：归一化、乱码修复、去重。

归一化规则（查询与入库共用同一套，保证"查"与"存"对齐）：
    - 手机号：去 +86/0086/86 前缀、去所有非数字，统一 11 位纯数字（首位 1）
    - 身份证：去空格、全角Ｘ→半角 X、统一大写
    - 地址：去首尾空白
    - 乱码：检测 latin-1 高位字节特征，尝试 GBK 反向还原
"""
import csv
import re
from collections import defaultdict


def normalize_phone(raw) -> str | None:
    if not raw:
        return None
    s = re.sub(r"^(?:\+86|0086|86)[-\s]?", "", str(raw).strip())
    s = re.sub(r"\D", "", s)
    if len(s) == 11 and s.startswith("1"):
        return s
    return None


def normalize_id(raw) -> str:
    if not raw:
        return ""
    return str(raw).strip().replace("Ｘ", "X").replace("ｘ", "X").upper()


def fix_mojibake(name: str) -> str:
    if not name:
        return ""
    if any(0xC0 <= ord(c) <= 0xFF for c in name):
        try:
            return name.encode("latin-1").decode("gbk")
        except Exception:
            return name
    return name


def clean(raw_path: str, out_path: str) -> int:
    """清洗 raw CSV → clean CSV，返回去重后的记录数。"""
    records = []
    with open(raw_path, "r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            phone = normalize_phone(row.get("phone", ""))
            if phone is None:
                continue
            name = fix_mojibake((row.get("name") or "").strip())
            cid = normalize_id(row.get("id_card", ""))
            addr = (row.get("address") or "").strip()
            src = (row.get("source") or "").strip()
            records.append((phone, name, cid, addr, src))

    # 去重：按手机号保留"非空字段最多"的一条
    best = {}
    for phone, name, cid, addr, src in records:
        score = sum(1 for v in (name, cid, addr) if v)
        if phone not in best or score > best[phone][0]:
            best[phone] = (score, name, cid, addr, src)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["phone", "name", "id_card", "address", "source"])
        for phone, (_, name, cid, addr, src) in sorted(best.items()):
            w.writerow([phone, name, cid, addr, src])

    return len(best)


if __name__ == "__main__":
    import sys
    raw = sys.argv[1] if len(sys.argv) > 1 else "data/raw_data.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "data/clean_data.csv"
    n = clean(raw, out)
    print(f"[clean] {raw} -> {out} (去重后 {n} 条)")

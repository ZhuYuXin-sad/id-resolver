# -*- coding: utf-8 -*-
"""归一化 / 去重 / 乱码修复 / 检索 的单元测试。"""
import os
import tempfile

from id_resolver.etl import normalize_phone, normalize_id, fix_mojibake, clean
from id_resolver.resolver import Resolver


def test_normalize_phone():
    assert normalize_phone("13800138000") == "13800138000"
    assert normalize_phone("+86 138-0013-8000") == "13800138000"
    assert normalize_phone("0086-13800138000") == "13800138000"
    assert normalize_phone("138 0013 8000") == "13800138000"
    assert normalize_phone("12345") is None          # 非法长度
    assert normalize_phone("23800138000") is None    # 非 1 开头


def test_normalize_id():
    assert normalize_id(" 11010119900101123x ") == "11010119900101123X"
    assert normalize_id("11010119900101123Ｘ") == "11010119900101123X"


def test_fix_mojibake():
    # "张三" 按 GBK 编码再 latin-1 解码得到 mojibake
    mojibake = "张三".encode("gbk").decode("latin-1", errors="ignore")
    assert fix_mojibake(mojibake) == "张三"


def test_clean_dedup():
    raw = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    raw.write("phone,name,id_card,address,source\n")
    raw.write("13800138000,张三,11010119900101123X,北京市朝阳区某街道1号,s\n")
    raw.write("+86 138-0013-8000,,11010119900101123x,北京市朝阳区某街道1号,s\n")  # 变体+缺失姓名
    raw.write("13900139000,李四,,,s\n")
    raw.close()
    out = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    out.close()
    n = clean(raw.name, out.name)
    assert n == 2  # 两个去重后的人


def test_resolver_lookup():
    d = tempfile.mkdtemp()
    raw = os.path.join(d, "raw.csv")
    clean_csv = os.path.join(d, "clean.csv")
    db = os.path.join(d, "t.duckdb")
    with open(raw, "w", encoding="utf-8") as f:
        f.write("phone,name,id_card,address,source\n")
        f.write("13800138000,张三,11010119900101123X,北京市朝阳区某街道1号,s\n")
    clean(raw, clean_csv)
    Resolver.build(clean_csv, db, force=True)
    r = Resolver(db)
    hit = r.lookup("+86 138-0013-8000")
    assert hit is not None and hit["name"] == "张三"
    assert r.lookup("19999999999") is None
    # 前缀模糊
    assert len(r.lookup_by_prefix("138")) >= 1
    # 姓名模糊
    assert any(x["name"] == "张三" for x in r.lookup_by_name("张"))
    r.close()


if __name__ == "__main__":
    test_normalize_phone()
    test_normalize_id()
    test_fix_mojibake()
    test_clean_dedup()
    test_resolver_lookup()
    print("全部测试通过")

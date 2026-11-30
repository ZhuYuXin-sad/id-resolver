# -*- coding: utf-8 -*-
"""可复现的合成数据生成器。

刻意注入真实泄露库常见的四类脏数据，供 ETL 管线处理：
    1. 手机号格式变体（+86 / 0086 / 空格 / 横线 / 区号）
    2. 重复记录（同一手机号出现多次，字段有差异或缺失）
    3. 字段缺失（姓名 / 身份证 / 住址 缺一或全缺）
    4. 编码乱码（UTF-8 字节被按 GBK 误读产生的 mojibake）
    5. 身份证全角/小写不规范

数据完全由确定性伪随机生成（seed 固定），可复现，不含任何真实个人信息。
"""
import csv
import os
import random
import sys

SURNAMES = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
GIVEN = list("伟芳娜敏静丽强磊军洋勇艳杰娟涛明超霞平刚桂英华玉兰文轩宇泽子涵浩然")
PROVINCES = ["北京市", "上海市", "广东省", "江苏省", "浙江省", "四川省", "湖北省", "山东省"]
CITIES = {
    "北京市": "朝阳区", "上海市": "浦东新区", "广东省": "深圳市", "江苏省": "南京市",
    "浙江省": "杭州市", "四川省": "成都市", "湖北省": "武汉市", "山东省": "青岛市",
}
AREA_CODES = ["110101", "310115", "440305", "320105", "330106", "510107", "420106", "370202"]


def gen_name(rng: random.Random) -> str:
    return rng.choice(SURNAMES) + "".join(rng.choice(GIVEN) for _ in range(rng.randint(1, 2)))


def gen_id(rng: random.Random) -> str:
    return f"{rng.choice(AREA_CODES)}{rng.randint(1960, 2005)}" \
           f"{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}{rng.randint(100, 999)}X"


def gen_phone(rng: random.Random) -> str:
    return rng.choice(["13", "15", "16", "17", "18", "19"]) + \
           "".join(str(rng.randint(0, 9)) for _ in range(9))


def gen_addr(rng: random.Random) -> str:
    p = rng.choice(PROVINCES)
    return f"{p}{CITIES[p]}某街道{rng.randint(1, 200)}号"


def phone_variant(phone: str, style: int) -> str:
    if style == 0:
        return "+86" + phone
    if style == 1:
        return phone[:3] + " " + phone[3:7] + " " + phone[7:]
    if style == 2:
        return phone[:3] + "-" + phone[3:7] + "-" + phone[7:]
    if style == 3:
        return "0086-" + phone
    return phone


def generate(out_path: str, n_people: int, seed: int = 20240101, dup_ratio: float = 0.15) -> None:
    """生成 n_people 个身份记录（含约 dup_ratio 比例的重复手机号）。"""
    rng = random.Random(seed)
    people = [
        {"phone": gen_phone(rng), "name": gen_name(rng),
         "id": gen_id(rng), "addr": gen_addr(rng)}
        for _ in range(n_people)
    ]

    # 制造重复手机号：复制一部分，并随机制造字段差异/缺失
    n_dup = int(n_people * dup_ratio)
    for p in rng.sample(people, n_dup):
        clone = dict(p)
        r = rng.random()
        if r < 0.3:
            clone["name"] = ""
        elif r < 0.5:
            clone["addr"] = ""
        elif r < 0.6:
            clone["id"] = clone["id"].lower()
        people.append(clone)

    # 组装最终行，注入变体/缺失/乱码
    data = []
    for p in people:
        phone = phone_variant(p["phone"], rng.randint(0, 4))
        name, addr, pid = p["name"], p["addr"], p["id"]
        if rng.random() < 0.05:
            pid = pid.replace("X", "Ｘ")
        r = rng.random()
        if r < 0.04:
            name = ""
        if r < 0.03:
            addr = ""
        if r < 0.02:
            pid = ""
        data.append([phone, name, pid, addr, "synthetic"])

    mojibake_idx = set(rng.sample(range(len(data)), int(len(data) * 0.05)))
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["phone", "name", "id_card", "address", "source"])
        for idx, (phone, name, pid, addr, src) in enumerate(data):
            if idx in mojibake_idx and name:
                try:
                    name = name.encode("gbk").decode("latin-1", errors="ignore")
                except Exception:
                    pass
            w.writerow([phone, name, pid, addr, src])

    print(f"[generate] {out_path} <- {len(data)} 行 (含 {n_dup} 重复、{len(mojibake_idx)} 乱码)")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2_000_000
    out = sys.argv[2] if len(sys.argv) > 2 else "data/raw_data.csv"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    generate(out, n)

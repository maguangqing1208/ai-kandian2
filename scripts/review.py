"""Score a matched two-week opening experiment. All numbers are manual Studio snapshots."""
import argparse
import csv
import math
import json
from pathlib import Path
from statistics import median

DAYS = (1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13)
ORDER = "ABBAABBAABBA"
METRICS = ("views24", "seconds24", "avg_pct24", "engaged7", "stay_pct7", "net_subs7")
FIELDS = ("day", "pair", "hook", "video_id", *METRICS)


def template(path):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for i, day in enumerate(DAYS):
            w.writerow([day, 1 + i // 2, ORDER[i]] + [""] * 7)


def value(raw, key):
    raw = raw.strip()
    if not raw:
        return None
    n = float(raw)
    if (not math.isfinite(n) or (key != "net_subs7" and n < 0)
            or (key == "stay_pct7" and n > 100)
            or (key in ("views24", "engaged7", "net_subs7") and not n.is_integer())):
        raise ValueError(f"{key} 数值错误")
    return n


def summarize(path):
    ids, rows = set(), {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("请保留模板表头与顺序")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("列数不匹配")
            day = int(row["day"])
            i = DAYS.index(day)
            if day in rows or int(row["pair"]) != 1 + i // 2 or row["hook"] != ORDER[i]:
                raise ValueError("日序、组别或开场顺序与计划冲突")
            nums = {k: value(row[k], k) for k in METRICS}
            vid = row["video_id"].strip()
            if vid in ids or (not vid and any(v is not None for v in nums.values())):
                raise ValueError("已有数据的行需要唯一 video_id")
            if vid:
                ids.add(vid)
            rows[day] = nums
    if set(rows) != set(DAYS):
        raise ValueError("应保留全部 12 个日序，暂缺数据留空")
    wins = {"A": 0, "B": 0, "tie": 0}
    stats = {}
    for h in "AB":
        stats[h] = {}
        for key in METRICS:
            nums = [rows[d][key] for i, d in enumerate(DAYS) if ORDER[i] == h and rows[d][key] is not None]
            stats[h][key] = {"n": len(nums), "median": median(nums) if nums else None}
    for j in range(0, 12, 2):
        first, second = (rows[d]["views24"] for d in DAYS[j:j+2])
        if first is not None and second is not None:
            wins["tie" if first == second else ORDER[j + int(second > first)]] += 1
    ready = sum(wins.values()) == 6 and all(stats[h]["engaged7"]["n"] == 6 for h in "AB")
    decision = "继续收集首日播放和七日深度观看"
    if ready:
        decision = "两种开场都保留"
        for h, other in (("A", "B"), ("B", "A")):
            if wins[h] >= 4 and stats[h]["engaged7"]["median"] > stats[other]["engaged7"]["median"]:
                decision = f"用六条相似选题复测 {h} 开场"
    return {"paired_wins24": wins, "medians": stats, "next": decision,
            "note": "仅用于排期。非随机同片试验，无法归因于开场。"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--init", action="store_true")
    args = p.parse_args()
    try:
        if args.init:
            template(args.csv)
        else:
            print(json.dumps(summarize(args.csv), ensure_ascii=False, indent=2))
    except (OSError, ValueError, csv.Error) as e:
        p.error(str(e))

"""Validate the editorial record, then write a versioned production packet."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

WINDOWS = {"short": (40, 50), "deep": (150, 170), "digest": (150, 170)}
TOKEN = re.compile(r"[A-Za-z0-9]+(?:[.+/_-][A-Za-z0-9]+)*(?:[%％]|\+{1,2})?|.", re.S)
BANNED = ("科普一下", "顺便科普", "下面解释一下", "欢迎来到AI看点", "以上就是今天的AI看点",
          "顺便把几个难词讲清楚", "先把概念讲清楚", "谢谢观看")


def require(ok, error):
    if not ok:
        raise ValueError(error)


def field(obj, key):
    s = obj.get(key)
    require(isinstance(s, str) and s.strip() and "\n" not in s and "\r" not in s, f"需要一行非空字段 {key}")
    return s.strip()


def subtitle(s, limit=28):
    # Count Latin glyphs as one cell and most Han characters as two. Check actual pixels at render.
    lines, line, width = [], "", 0
    for token in TOKEN.findall(s):
        if len(token) == 1 and (token.isspace() or unicodedata.category(token).startswith("P")):
            token = " "
        if token == " " and (not line or line.endswith(" ")):
            continue
        n = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in token)
        require(n <= limit, "单个术语太长，请重排字幕")
        if width + n > limit:
            lines.append(line.rstrip())
            line, width = "", 0
            if token == " ":
                continue
        line += token
        width += n
    if line.strip():
        lines.append(line.strip())
    require(0 < len(lines) <= 2, "字幕为空或超过两行，请按语义拆分配音片段")
    return "\n".join(lines)


def check(data):
    require(isinstance(data, dict), "输入须为对象")
    mode = field(data, "mode")
    require(mode in WINDOWS, "mode 应为 short、deep 或 digest")
    date = field(data, "date")
    require(bool(re.fullmatch(r"\d{8}", date)), "日期须为 YYYYMMDD")
    dt.datetime.strptime(date, "%Y%m%d")
    for k in ("topic", "summary", "question"):
        field(data, k)
    hook = field(data, "hook")
    require(hook in ("A", "B"), "开场必须为 A 或 B")
    for k in ("A", "B"):
        title = field(data["titles"], k)
        require(len(title) <= 55 and "#" not in title and not re.match(r"^(?:20\d\d|AI\s*看点|今天是)", title),
                "标题需直接进入内容，去掉日期、标签与栏目开场")
    require(data["titles"]["A"] != data["titles"]["B"], "请准备两种不同的标题")
    shots = data["shots"]
    require(isinstance(shots, list) and len(shots) >= 4, "需要独立开场、证据、解释、收束")
    roles = [field(s, "role") for s in shots]
    require(roles[0] == "hook" and roles[1] == "evidence" and roles[-1] == "close"
            and "explain" in roles[2:-1] and set(roles[1:-1]) <= {"evidence", "explain", "limit"},
            "开场后立即给证据，再解释和收束")
    require(len(field(shots[0], "say")) <= 20, "首句过长，请压缩至实测 3 秒内")
    spoken = []
    for i, shot in enumerate(shots, 1):
        say, caption = field(shot, "say"), field(shot, "caption")
        head, visual = field(shot, "head"), field(shot, "visual")
        require(len(head) <= 16, "单镜标题最多 16 字，建议 8 至 12 字")
        for s in (say, caption, head):
            clean = re.sub(r"[\s，。！、,!.]", "", s)
            require(not any(b in clean for b in BANNED), f"镜头 {i} 删除套话")
            require(not re.search("上下文(?:就)?是(?:智能体的|模型的|外接的)?知识库", clean), "请更正上下文定义")
        if i == 1:
            require(not re.match(r"^(?:今天是|今天有|第一条|20\d{2})", say), "删除报时开场")
        subtitle(caption)
        spoken.append(say)
    if "openings" in data:
        options = data["openings"]
        field(options, "reason")
        for h in ("A", "B"):
            for key in ("head", "say", "visual"):
                proposed = field(options[h], key)
                if h == hook:
                    require(proposed == field(shots[0], key), f"实拍开场与选中的 {h} 方案不符，请核对 {key}")
        require(options["A"]["say"] != options["B"]["say"], "请设计两种不同的开场")
    for key in ("facts", "terms"):
        reviews = data[key]
        require(isinstance(reviews, list) and reviews, f"缺失核查表 {key}")
        for r in reviews:
            for k in ("label", "quote", "source", "status"):
                field(r, k)
            require(r["status"] in ("pass", "fixed"), f"仍待核对 {r['label']}")
            require(any(r["quote"] in line for line in spoken), f"核查句与口播不符 {r['label']}")
            u = urlsplit(r["source"])
            require(u.scheme in ("https", "http") and u.hostname and not u.username and
                    u.hostname not in ("example.com", "example.org", "localhost"), "请附可核对的原始资料链接")
            if r["status"] == "fixed":
                field(r, "before")
    require(data.get("checked_shots") == spoken, "请核实每条口播，将逐条核对后的句子按顺序记录到 checked_shots")
    require(data.get("reviewed") is True, "核查未结束，暂不配音")
    return data


def table(entries):
    def esc(v):
        return v.replace("|", r"\|")
    lines = ["| 术语或事实 | 口播原句 | 来源 | 状态 |", "|---|---|---|---|"]
    for r in entries:
        lines.append("| " + " | ".join(esc(r[k]) for k in ("label", "quote", "source", "status")) + " |")
    return "\n".join(lines)


def documents(d):
    check(d)
    sources = list(dict.fromkeys(r["source"] for r in d["facts"] + d["terms"]))
    corrections = [f"- {r['before']} → {r['quote']}  {r['source']}" for r in d["facts"] + d["terms"]
                   if r["status"] == "fixed"]
    desc = "\n\n".join([d["summary"], "资料与依据\n" + "\n".join(sources), d["question"], d["date"] + "  #AI看点"])
    docs = {"narration.md": "\n\n".join(s["say"] for s in d["shots"]),
            "academic-definition-check.md": table(d["terms"]),
            "fact-check.md": table(d["facts"]) + "\n\n## 纠正记录\n" + ("\n".join(corrections) or "无"),
            "title.txt": d["titles"][d["hook"]],
            "description.txt": desc,
            "storyboard.md": "\n\n".join(f"{n}. {s['head']} / {s['role']}  {s['visual']}"
                                          for n, s in enumerate(d["shots"], 1)),
            "episode.json": json.dumps(d, ensure_ascii=False, indent=2)}
    if "openings" in d:
        blocks = []
        for h in ("A", "B"):
            proposal = d["openings"][h]
            blocks.append(f"## {h} · {d['titles'][h]}\n\n首屏文字  {proposal['head']}\n\n"
                          f"第一句  {proposal['say']}\n\n画面  {proposal['visual']}")
        docs["hooks.md"] = "\n\n".join(blocks + [f"本次采用 {d['hook']}。{d['openings']['reason']}"])
    return docs


def pack(path, out):
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    docs = documents(d)
    out.mkdir(parents=True, exist_ok=False)
    for key, value in docs.items():
        (out / key).write_text(value + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("new_folder", type=Path)
    args = p.parse_args()
    try:
        print(pack(args.plan, args.new_folder))
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as e:
        p.error(str(e))

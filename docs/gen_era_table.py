#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由 src/twha/js/era.js 生成《历代年号表.md》。

era_cn / era_jp 的结构：二维数组，每个元素为 [起始年, 年号名]，
年号名可能带 "[政权]" 前缀（如 "[魏]黄初"、"[北]暦應"），null 表示该政权结束。
本脚本把年号归一化成：朝代/政权、年号、起始年、结束年。
"""
import os
import re

SRC = "/home/webadmin/Timeline/src/twha/js/era.js"
OUT = "/home/webadmin/Timeline/docs/历代年号表.md"

src = open(SRC, encoding="utf-8").read()
i_jp = src.index("var era_jp = [")
i_cn = src.index("var era_cn = [")
i_end = src.index("export {")

entry_re = re.compile(r"\[\s*(-?\d+)\s*,\s*(null|\"[^\"]*\")\s*\]")


def parse(region):
    out = []
    for m in entry_re.finditer(region):
        y = int(m.group(1))
        name = m.group(2)
        name = None if name == "null" else name[1:-1]
        out.append((y, name))
    return out


cn_raw = parse(src[i_cn:i_end])
jp_raw = parse(src[i_jp:i_cn])

PREFIX_RE = re.compile(r"^\[([^\]]+)\](.*)$")


def infer(raw, fallback, use_ctx=True):
    """归一化年号。use_ctx=False 时（日本）无前缀的年号一律归为「日本」，
    否则会误把北朝结束后的本朝年号标成「北」。"""
    entries = []
    ctx = None
    ctx_end = {}
    for y, name in raw:
        if name is None:
            if ctx:
                ctx_end[ctx] = y
            continue
        m = PREFIX_RE.match(name)
        if m:
            ctx = m.group(1)
            dynasty = ctx
            era = m.group(2) or ctx
        else:
            dynasty = (ctx or fallback(y)) if use_ctx else fallback(y)
            era = name
        entries.append({"start": y, "dynasty": dynasty, "era": era})
    return entries, ctx_end


def cn_fallback(y):
    if y < 6:
        return "西汉"
    if y <= 22:
        return "新"
    if y <= 24:
        return "更始"
    return "东汉"


cn_entries, cn_ctx_end = infer(cn_raw, cn_fallback, use_ctx=True)
jp_entries, jp_ctx_end = infer(jp_raw, lambda y: "日本", use_ctx=False)


def add_ends(entries, ctx_end):
    by_dy = {}
    for e in entries:
        by_dy.setdefault(e["dynasty"], []).append(e["start"])
    for k in by_dy:
        by_dy[k].sort()
    sorted_all = sorted(entries, key=lambda e: e["start"])
    for e in entries:
        arr = by_dy.get(e["dynasty"], [])
        lo, hi = 0, len(arr)
        while lo < hi:
            mid = (lo + hi) // 2
            if arr[mid] <= e["start"]:
                lo = mid + 1
            else:
                hi = mid
        if lo < len(arr):
            nxt = arr[lo]
        elif e["dynasty"] in ctx_end and ctx_end[e["dynasty"]] > e["start"]:
            nxt = ctx_end[e["dynasty"]]
        else:
            nxt = None
            for x in sorted_all:
                if x["start"] > e["start"]:
                    nxt = x["start"]
                    break
        e["end"] = None if nxt is None else nxt - 1


add_ends(cn_entries, cn_ctx_end)
add_ends(jp_entries, jp_ctx_end)


def md_table(entries):
    lines = [
        "| 序号 | 朝代/政权 | 年号 | 起始年 | 结束年 | 持续(年) |",
        "| ---: | :--- | :--- | ---: | ---: | ---: |",
    ]
    for i, e in enumerate(entries, 1):
        end = "—" if e["end"] is None else str(e["end"])
        dur = "" if e["end"] is None else str(e["end"] - e["start"] + 1)
        lines.append(
            "| {} | {} | {} | {} | {} | {} |".format(
                i, e["dynasty"], e["era"], e["start"], end, dur
            )
        )
    return "\n".join(lines)


cn_sorted = sorted(cn_entries, key=lambda e: e["start"])
jp_sorted = sorted(jp_entries, key=lambda e: e["start"])

doc = []
doc.append("# 历代年号表")
doc.append("")
doc.append("> 资料来源：`src/twha/js/era.js`（项目内置的 `era_cn` 中国年号、`era_jp` 日本年号）。")
doc.append("> 由 `docs/gen_era_table.py` 自动生成，与地图时间线使用的 `src/components/era_data.js` 数据保持一致。")
doc.append("")
doc.append("## 概览")
doc.append("")
doc.append("- 中国年号：**{}** 条".format(len(cn_sorted)))
doc.append("- 日本年号：**{}** 条".format(len(jp_sorted)))
doc.append("- 说明：带 `[政权]` 前缀的年号已拆出「朝代/政权」列；并行政权（如魏/蜀/吴、北朝/南朝）会按年代交错排列。")
doc.append("- 结束年：同一朝代/政权内下一个年号的起始年减 1；末条年号若无后续记录记为 `—`。")
doc.append("")
doc.append("## 中国历代年号")
doc.append("")
doc.append(md_table(cn_sorted))
doc.append("")
doc.append("## 日本年号")
doc.append("")
doc.append(md_table(jp_sorted))
doc.append("")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(doc) + "\n")
print("written:", OUT)
print("cn:", len(cn_sorted), "jp:", len(jp_sorted))

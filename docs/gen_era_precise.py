#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
历代年号精确数据生成器（精确到日）
数据源：DILA-edu/Authority-Databases 的权威时间库，经 kltng/calendar_converter
转换为 SQLite（data/calendar.db），核心视图 era_summary：
    era_id, era_name, emperor_name, dynasty_name, country, start_jdn, end_jdn

处理：
1. 只取 chinese / japanese（与地图时间线「中国 / 东亚」两行一致）。
2. 同一 (country, dynasty, era_name) 在 DILA 中会因皇帝更替被拆成多行，
   需要按 JDN 合并为一段；若同名年号在不相连的时段被重复使用（如唐·上元），
   则保留为多段，序号后缀 (2)、(3)…
3. 日期展示：JDN < 2299161（1582-10-15 格里高利改历）用儒略历，
   之后用格里高利历 —— 与用户示例「开元 713-12-22 ~ 742-02-09」一致。
输出：
    docs/历代年号表.md          精确到日的年号表
    src/components/era_precise_data.js  前端运行时数据模块
"""
import os
import sqlite3
import sys

from zhconv import convert as zh_to_simp

CC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'era_precise', 'cc')
sys.path.insert(0, os.path.join(CC_DIR, 'src'))
from calendar_converter.converter import jdn_to_gregorian, jdn_to_julian  # noqa: E402

DB_PATH = os.path.join(CC_DIR, 'data', 'calendar.db')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Timeline/
MD_PATH = os.path.join(ROOT, 'docs', '历代年号表.md')
JS_PATH = os.path.join(ROOT, 'src', 'components', 'era_precise_data.js')

GREGORIAN_START = 2299161  # 1582-10-15 (Gregorian)


def display_date(jdn):
    if jdn is None:
        return ''
    if jdn < GREGORIAN_START:
        y, m, d = jdn_to_julian(jdn)
    else:
        y, m, d = jdn_to_gregorian(jdn)
    return '%04d-%02d-%02d' % (y, m, d)


def greg_date(jdn):
    if jdn is None:
        return ''
    y, m, d = jdn_to_gregorian(jdn)
    return '%04d-%02d-%02d' % (y, m, d)


def _dynasty_compat(a, b):
    """政权是否属于同一系（明 与 南明 视为同系，便于用后继年号校正边界）。"""
    if not a or not b:
        return a == b
    return a == b or a in b or b in a


def clamp_ends(rows):
    """修正 DILA month 表对个别 era_id 的过度延续。

    权威库中少数年号（典型：明·崇禎）的 month 行被延续到远超其朝代的年代，
    导致 MAX(last_jdn) 错误（如崇禎被排到 1895）。同一政权系内，一个年号
    不可能延续到本系下一个年号开始之后，因此把 end_jdn 截断为
    「同系下一个年号起始日 - 1」。正常年号的 month 边界本就 ≤ 后继年号起点，
    此操作不改变正确数据。
    """
    rows_sorted = sorted((r for r in rows if r['start_jdn'] is not None),
                         key=lambda r: r['start_jdn'])
    by_country = {}
    for r in rows_sorted:
        by_country.setdefault(r['country'], []).append(r)

    for r in rows:
        s = r['start_jdn']
        if s is None or r['end_jdn'] is None:
            continue
        for nxt in by_country.get(r['country'], []):
            if nxt['start_jdn'] > s and _dynasty_compat(r['dynasty'], nxt['dynasty']):
                r['end_jdn'] = min(r['end_jdn'], nxt['start_jdn'] - 1)
                break


def merge_eras(rows):
    """rows: dicts with country,dynasty,era,emperor,start_jdn,end_jdn.
    Returns merged entries (gap-split), each with seq index."""
    groups = {}
    for r in rows:
        key = (r['country'], r['dynasty'], r['era'])
        groups.setdefault(key, []).append(r)

    merged = []
    for (country, dynasty, era), rs in groups.items():
        rs = sorted(rs, key=lambda x: (x['start_jdn'] if x['start_jdn'] is not None else 0))
        cur = None
        seq = 0
        for r in rs:
            if cur is None:
                cur = dict(r)
                continue
            if r['start_jdn'] is not None and cur['end_jdn'] is not None and r['start_jdn'] <= cur['end_jdn'] + 1:
                # 连续/相接：合并
                cur['end_jdn'] = max(cur['end_jdn'], r['end_jdn'] or 0)
                em = r['emperor']
                if em and em not in cur['emperor']:
                    cur['emperor'] = (cur['emperor'] + '、' + em) if cur['emperor'] else em
                continue
            seq += 1
            merged.append(make_entry(cur, country, dynasty, era, seq))
            cur = dict(r)
        if cur is not None:
            merged.append(make_entry(cur, country, dynasty, era, seq))
    merged.sort(key=lambda x: (x['country'], x['start_jdn'] or 0))
    return merged


def make_entry(r, country, dynasty, era, seq):
    start_jdn = r['start_jdn']
    end_jdn = r['end_jdn']
    name = era
    if seq:
        name = '%s(%d)' % (era, seq + 1)
    start_date = display_date(start_jdn)
    end_date = display_date(end_jdn)
    start_year = int(start_date[:4]) if start_date else None
    end_year = int(end_date[:4]) if end_date else None
    dur = (end_year - start_year) if (start_year is not None and end_year is not None) else None
    return {
        'key': '%s|%s|%s|%s' % (country, dynasty, era, start_jdn),
        'country': country,
        'start_jdn': start_jdn,
        'end_jdn': end_jdn,
        'dynasty': dynasty,
        'era': era,
        'emperor': r['emperor'] or '',
        'start': start_year,
        'end': end_year,
        'start_date': start_date,
        'end_date': end_date,
        'start_greg': greg_date(start_jdn),
        'end_greg': greg_date(end_jdn),
        'duration': dur,
        # 简体别名，仅用于搜索匹配（展示仍用繁体）
        'era_simp': zh_to_simp(era, 'zh-cn'),
        'dynasty_simp': zh_to_simp(dynasty, 'zh-cn'),
    }


def fmt_year(y):
    return '至今' if y is None else str(y)


def write_md(entries, path):
    by_country = {'chinese': [], 'japanese': []}
    for e in entries:
        by_country.setdefault(e['country'], []).append(e)

    lines = []
    lines.append('# 历代年号表（精确到日）')
    lines.append('')
    lines.append('> 数据源：`DILA-edu/Authority-Databases`（佛教权威数据库 · 权威时间库）经 '
                 '`kltng/calendar_converter` 转换为 SQLite，取自 `era_summary` 视图的 JDN 起止。')
    lines.append('> 日期口径：1582-10-15 之前用**儒略历**，之后用**格里高利历**'
                 '（例如「开元」= 713-12-22 ~ 742-02-09 即儒略历口径）。')
    lines.append('> 同一政权内同名年号因皇帝更替被拆成多行，已按 JDN 合并为一段；'
                 '同名年号在不相连时段重复使用时保留为多段（后缀 (2)(3)…）。')
    lines.append('')
    country_names = {'chinese': '中国', 'japanese': '日本'}
    for country in ('chinese', 'japanese'):
        rs = by_country.get(country, [])
        lines.append('## %s（%d 个年号段）' % (country_names[country], len(rs)))
        lines.append('')
        lines.append('| 序号 | 朝代/政权 | 年号 | 皇帝 | 起始日期 | 结束日期 | 起始年 | 结束年 | 持续(年) |')
        lines.append('| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |')
        for i, e in enumerate(rs, 1):
            lines.append('| %d | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                i, e['dynasty'], e['era'], e['emperor'] or '—',
                e['start_date'] or '—', e['end_date'] or '至今',
                e['start'] if e['start'] is not None else '—',
                e['end'] if e['end'] is not None else '至今',
                e['duration'] if e['duration'] is not None else '—'))
        lines.append('')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def write_js(entries, path):
    by_country = {'chinese': [], 'japanese': []}
    for e in entries:
        by_country.setdefault(e['country'], []).append(e)

    def dump(rs):
        out = []
        for e in rs:
            out.append(
                "    { key: '%s', country: '%s', dynasty: '%s', era: '%s', emperor: '%s',"
                " start: %s, end: %s, start_date: '%s', end_date: '%s',"
                " era_simp: '%s', dynasty_simp: '%s' }" % (
                    e['key'], e['country'], e['dynasty'], e['era'], e['emperor'],
                    e['start'] if e['start'] is not None else 'null',
                    e['end'] if e['end'] is not None else 'null',
                    e['start_date'], e['end_date'],
                    e['era_simp'], e['dynasty_simp']))
        return ',\n'.join(out)

    js = []
    js.append('// 历代年号精确数据（精确到日）')
    js.append('// 由 docs/gen_era_precise.py 从 DILA authority_time / calendar.db 的 era_summary 生成，请勿手改。')
    js.append('// country: chinese=中国, japanese=日本。日期口径：1582-10-15 前儒略历，后格里高利历。')
    js.append('')
    js.append('export const era_entries_precise = [')
    js.append(dump(by_country['chinese']))
    js.append(',')
    js.append(dump(by_country['japanese']))
    js.append(']')
    js.append('')
    js.append('export const era_cn_precise = era_entries_precise.filter((e) => e.country === \'chinese\')')
    js.append('export const era_jp_precise = era_entries_precise.filter((e) => e.country === \'japanese\')')
    js.append('')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(js))


def main():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    rows = []
    for country in ('chinese', 'japanese'):
        cur.execute(
            """
            SELECT es.era_name, es.emperor_name, es.dynasty_name, es.country,
                   es.start_jdn, es.end_jdn
            FROM era_summary es
            WHERE es.country = ?
              AND es.era_name IS NOT NULL
              AND TRIM(es.era_name) NOT IN ('', '（無年號）')
            ORDER BY es.start_jdn
            """, (country,))
        for name, emp, dy, c, s, e in cur.fetchall():
            rows.append({
                'country': c,
                'dynasty': (dy or '').strip(),
                'era': name.strip(),
                'emperor': (emp or '').strip(),
                'start_jdn': s,
                'end_jdn': e,
            })
    con.close()

    clamp_ends(rows)
    merged = merge_eras(rows)
    # 过滤无法定位（缺 JDN）的段
    # 仅保留真正的年号：剔除 DILA 用括号标注的占位段（（無年號）/（後元）/（中元）等）。
    merged = [e for e in merged if e['start'] is not None and not e['era'].startswith('（') and not e['era'].startswith('(')]
    write_md(merged, MD_PATH)
    write_js(merged, JS_PATH)

    cn = [e for e in merged if e['country'] == 'chinese']
    jp = [e for e in merged if e['country'] == 'japanese']
    print('合并前原始行数: chinese=%d japanese=%d' % (
        len([r for r in rows if r['country'] == 'chinese']),
        len([r for r in rows if r['country'] == 'japanese'])))
    print('合并后年号段: chinese=%d japanese=%d total=%d' % (len(cn), len(jp), len(merged)))
    print('MD ->', MD_PATH)
    print('JS ->', JS_PATH)
    for e in merged:
        if e['era'] in ('開元', '崇禎', '令和'):
            print('  样例', e['country'], e['dynasty'], e['era'], e['emperor'],
                  e['start_date'], '~', e['end_date'], '| 公历', e['start_greg'], '~', e['end_greg'])


if __name__ == '__main__':
    main()

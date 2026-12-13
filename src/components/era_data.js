// 历代年号数据：来源于 DILA 权威资料库（docs/gen_era_precise.py 生成）。
// 数据源为 src/components/era_precise_data.js（精确到日），与
// docs/历代年号表.md 同一套数据，供时间线叠加年号行与搜索定位使用。
import { era_entries_precise } from './era_precise_data.js'

const COUNTRY_LABEL = { chinese: '中国', japanese: '日本' }

// 把精确到日的原始条目归一化为时间线条目（年份用于定位，日期用于展示）。
const era_entries = era_entries_precise.map((e) => ({
  key: e.key,
  country: COUNTRY_LABEL[e.country] || e.country,
  dynasty: e.dynasty,
  era: e.era,
  emperor: e.emperor,
  start: e.start,
  end: e.end,
  start_date: e.start_date,
  end_date: e.end_date,
  era_simp: e.era_simp,
  dynasty_simp: e.dynasty_simp,
}))

const era_cn = era_entries.filter((e) => e.country === '中国')
const era_jp = era_entries.filter((e) => e.country === '日本')

// 时间线上叠加的年号行：中国区域一行「年号」，东亚区域一行「日本年号」。
export const era_rows_cn = [{ name: '年号', entries: era_cn }]
export const era_rows_jp = [{ name: '日本年号', entries: era_jp }]

export function era_rows_for(areaName) {
  if (areaName === '中国') return era_rows_cn
  if (areaName === '东亚') return era_rows_jp
  return []
}

// 把年号名归一为「可比对」的形态：去掉末尾的「年号/年」。
function normalizeName(q) {
  return q.replace(/(年号|年)$/, '')
}

function sortByStart(list) {
  return list.slice().sort((a, b) => (a.start - b.start) || (a.era.length - b.era.length) || a.era.localeCompare(b.era))
}

// 搜索：支持按年号（精确/包含，繁简皆可）、按朝代政权、按年代数字定位。
// 命中多条时返回全部，由调用方回车循环选中下一条。
export function search_era(query) {
  const q = String(query == null ? '' : query).trim()
  if (!q) return { query: q, type: 'none', year: null, eras: [], count: 0 }
  const qName = normalizeName(q)

  // 1) 年号：繁体名 / 简体别名，精确优先，其次包含。
  let hits = era_entries.filter((e) => e.era === qName || e.era_simp === qName)
  if (!hits.length) {
    hits = era_entries.filter((e) => e.era && (e.era.indexOf(qName) >= 0 || (e.era_simp && e.era_simp.indexOf(qName) >= 0)))
  }
  if (hits.length) {
    return { query: q, type: 'era', year: hits[0].start, eras: sortByStart(hits), count: hits.length }
  }

  // 2) 朝代/政权。
  hits = era_entries.filter((e) => e.dynasty && (e.dynasty === qName || e.dynasty.indexOf(qName) >= 0 ||
    (e.dynasty_simp && (e.dynasty_simp === qName || e.dynasty_simp.indexOf(qName) >= 0))))
  if (hits.length) {
    return { query: q, type: 'dynasty', year: hits[0].start, eras: sortByStart(hits), count: hits.length }
  }

  // 3) 年代数字定位：如 713、公元713、前221、-221、713年。
  const ym = q.match(/^(?:前|公元|AD|BC|-)?\s*(\d{1,5})\s*(?:年|年号|公元|AD|BC)?$/i)
  if (ym) {
    let y = parseInt(ym[1], 10)
    if (/前|BC/i.test(q)) y = -y
    const hits2 = era_entries.filter((e) => y >= e.start && (e.end == null || y <= e.end))
    return { query: q, type: 'year', year: y, eras: sortByStart(hits2), count: hits2.length }
  }

  return { query: q, type: 'none', year: null, eras: [], count: 0 }
}

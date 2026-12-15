import { useEffect, useState } from 'react'
import { api } from './lib.js'
import { FactorFigure } from './GuideFigures.jsx'

// 植株分組表 (backend/plantfactors.py, fork v0.16.0.1): what was done to each plant besides its treatment (an
// inoculation, a concentration ...). The columns and their levels come from the person's own table; nothing is named
// in the app. Without a table nothing changes.
const EXAMPLE = '處理\t株號\t接種\t接種方式\nT2\t2-7\tCK\t\nT2\t2-8\tBC\tM1\nT2\t2-9\tBC\tM2'

export default function FactorPanel({ eid, setErr, reload }) {
  const [o, setO] = useState(null)
  const [text, setText] = useState('')
  const [light, setLight] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const [edit, setEdit] = useState({})               // {column key: {unit, notes: {level: text}}} being typed
  useEffect(() => { api(`/api/exps/${eid}/factors`).then(setO).catch(e => setErr(e.message)) }, [eid, setErr])
  if (!o) return null
  const t = o.table
  const call = async (path, method, body, done) => {
    setBusy(true); setMsg(null)
    try { const r = await api(`/api/exps/${eid}/factors${path}`, { method, body: body ? JSON.stringify(body) : undefined }); setO(r); setMsg(done?.(r) ?? null); reload() } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  const keep = () => t ? { kinds: Object.fromEntries(t.columns.map(c => [c.key, c.kind])), units: Object.fromEntries(t.columns.map(c => [c.key, c.unit || ''])),
    notes: Object.fromEntries(t.columns.map(c => [c.key, c.notes])) } : {}
  const upload = () => call('', 'PUT', { text, fixed_light: light.trim() || null, ...keep() }, r => { setText(''); return `已讀入 ${r.table.rows.length} 株、${r.table.columns.length} 個欄位。` })
  const cats = t ? t.columns.filter(c => c.kind === 'category') : []
  const saveCol = c => {
    const e = edit[c.key] || {}
    call('/column', 'PATCH', { key: c.key, unit: e.unit ?? c.unit ?? '', notes: { ...c.notes, ...(e.notes || {}) } }, () => { setEdit(x => { const y = { ...x }; delete y[c.key]; return y }); return `「${c.key}」已更新。` })
  }

  return (
    <details className="panel" open={!!t}>
      <summary><b>植株分組表</b> <span className="small muted">（選用）處理之外，每一株還有別的分組，例如接種、接種方式、濃度 · {t ? `${t.rows.length} 株、${t.columns.length} 個欄位${o.group ? `，依「${o.group}」分組` : ''}` : '沒有用'}</span></summary>
      <p className="small" style={{ margin: '8px 0' }}>app 的「處理」只有一個欄位（例如光源）。實驗還有第二個因子時（對照／接種、接種方式、孢子濃度、接種量），把每一株的值做成一張表貼進來。
        分組是跟著<b>植株</b>走的：同一株在每個日期都是同一個值，接種前的日期也一樣，所以可以比同一株從頭到尾的變化。欄位名稱和值都由你決定，app 不會預設任何名稱。</p>
      <FactorFigure />
      {t && <>
        <div className="tbl"><table className="mini">
          <thead><tr><th style={{ textAlign: 'left' }}>欄位</th><th>類型</th><th>單位</th><th style={{ textAlign: 'left' }}>每個值的說明（寫進 Excel）</th><th /></tr></thead>
          <tbody>{t.columns.map(c => {
            const e = edit[c.key] || {}
            return <tr key={c.key}>
              <td style={{ textAlign: 'left' }}><b>{c.key}</b></td>
              <td><select value={c.kind} disabled={busy} onChange={ev => call('/column', 'PATCH', { key: c.key, kind: ev.target.value })}>
                <option value="category">類別</option><option value="number">數值</option></select></td>
              <td><input className="txt" style={{ width: 90 }} disabled={busy} placeholder={c.kind === 'number' ? '例如 spores/mL' : ''} value={e.unit ?? c.unit ?? ''} onChange={ev => setEdit({ ...edit, [c.key]: { ...e, unit: ev.target.value } })} /></td>
              <td style={{ textAlign: 'left' }}>{c.levels.slice(0, 12).map(lv => <label key={lv} className="small" style={{ display: 'inline-flex', gap: 4, marginRight: 10 }}>{lv}
                <input className="txt" style={{ width: 170 }} disabled={busy} placeholder="選填" value={(e.notes || {})[lv] ?? c.notes[lv] ?? ''} onChange={ev => setEdit({ ...edit, [c.key]: { ...e, notes: { ...(e.notes || {}), [lv]: ev.target.value } } })} /></label>)}
                {c.levels.length > 12 && <span className="small muted">…共 {c.levels.length} 個值</span>}</td>
              <td>{edit[c.key] && <button className="small" disabled={busy} onClick={() => saveCol(c)}>儲存</button>}</td>
            </tr>
          })}</tbody>
        </table></div>
        <div className="ctrl">
          <label><b>比較時的分組</b> <select value={o.group || ''} disabled={busy} onChange={e => call('/group', 'PUT', { key: e.target.value || null }, r => r.group ? `現在的組別是「處理${o.sep}${r.group}」：比較、生長曲線和 Excel 都會用。` : '回到只用處理分組。')}>
            <option value="">只用處理（和原本一樣）</option>{cats.map(c => <option key={c.key} value={c.key}>處理 {o.sep} {c.key}</option>)}</select></label>
          {!cats.length && <span className="small muted">要有「類別」欄位才能拿來分組。</span>}
        </div>
        <p className="small" style={{ margin: '4px 0' }}>{o.n_plants_found} / {o.n_plants} 株在表裡找得到。
          {o.plants_missing.length > 0 && <span className="warnc"> 表裡沒有：{o.plants_missing.slice(0, 12).map(p => `${p.light} 第 ${p.plant} 株`).join('、')}{o.plants_missing.length > 12 ? ' …' : ''}{o.group ? '（依分組比較時不算進去）' : ''}。</span>}
          {o.rows_missing.length > 0 && <span className="warnc"> 表裡有、實驗裡找不到的植株：{o.rows_missing.slice(0, 12).map(p => `${p.light} 第 ${p.plant} 株`).join('、')}{o.rows_missing.length > 12 ? ' …' : ''}（處理名稱或株號寫法不同？）。</span>}</p>
      </>}
      <details className="rx" open={!t}>
        <summary>{t ? '換一張表（會取代現在的表；欄位的類型、單位和說明會保留）' : '貼上表格'}</summary>
        <p className="small muted" style={{ margin: '6px 0' }}>從 Excel 選取含標題的整個表格複製，貼在下面。標題要有「處理」（或 光源、treatment）和「株號」（或 plant）；「批次」可有可無。株號可以寫 7 或 2-7（取最後一個數字）。其他每一欄都是一個分組欄位：全部是數字的欄當成「數值」（例如濃度），其餘是「類別」。空白的格子 = 這一株沒有這個值。</p>
        <textarea className="txt" rows={6} style={{ width: '100%', fontFamily: 'monospace' }} placeholder={EXAMPLE} disabled={busy} value={text} onChange={e => setText(e.target.value)} />
        <div className="ctrl">
          <label className="small" title="表裡沒有處理欄時才填">全部是同一個處理 <input className="txt" style={{ width: 80 }} value={light} placeholder="選填" onChange={e => setLight(e.target.value)} /></label>
          <button disabled={busy || !text.trim()} onClick={upload}>讀入</button>
          {t && <button className="ghost" disabled={busy} onClick={() => window.confirm('刪除植株分組表？比較和生長曲線會回到只用處理分組。') && call('', 'DELETE', null, () => '已刪除植株分組表。')}>刪除這張表</button>}
        </div>
      </details>
      {msg && <p className="small okmsg">{msg}</p>}
    </details>
  )
}

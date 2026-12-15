import { useEffect, useState } from 'react'
import { api } from './lib.js'
import { PlantMapFigure } from './GuideFigures.jsx'

// 株號對照表 (backend/plantmap.py, fork v0.16.0.1): which plant stands at which position of a photo, for experiments
// whose plants are put into new trays part way (an inoculation). Without rows nothing changes: the photos are numbered
// from their start numbers as before.
const EMPTY = { light: '', folder: '', date_from: '', date_to: '', nth: '', numbers: '', note: '' }
const asForm = r => ({ ...EMPTY, ...Object.fromEntries(Object.entries(r).filter(([k]) => k in EMPTY).map(([k, v]) => [k, v == null ? '' : Array.isArray(v) ? v.join(', ') : String(v)])) })

export default function PlantMapPanel({ eid, stamp, setErr, onApplied }) {
  const [t, setT] = useState(null)
  const [rows, setRows] = useState(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  useEffect(() => {
    let on = true
    api(`/api/exps/${eid}/frames/plantmap`).then(r => { if (on) { setT(r); setRows(r.rows.map(asForm)) } }).catch(e => setErr(e.message))
    return () => { on = false }
  }, [eid, stamp, setErr])
  if (!t || !rows) return null

  const saved = JSON.stringify(t.rows.map(asForm)), dirty = JSON.stringify(rows) !== saved
  const set = (k, f, v) => setRows(rows.map((r, i) => (i === k ? { ...r, [f]: v } : r)))
  const run = async (fn, done) => {
    setBusy(true); setMsg(null)
    try { const r = await fn(); setMsg(done(r)) } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  const save = () => run(async () => {
    const r = await api(`/api/exps/${eid}/frames/plantmap`, { method: 'PUT', body: JSON.stringify({ rows: rows.filter(r => Object.values(r).some(v => String(v).trim())) }) })
    setT(r); setRows(r.rows.map(asForm)); return r
  }, r => `已儲存 ${r.rows.length} 列。${r.n_to_apply ? `有 ${r.n_to_apply} 張照片的株號和表不同：按「套用到照片」。` : ''}`)
  const apply = hand => run(async () => {
    const r = await api(`/api/exps/${eid}/frames/plantmap/apply`, { method: 'POST', body: JSON.stringify({ overwrite_hand: hand }) })
    setT(r.table); setRows(r.table.rows.map(asForm)); onApplied(); return r
  }, r => `${r.changed} 張照片的株號已照表更新${r.back_to_start ? `，${r.back_to_start} 張不再對到任何一列，回到起始株號接續` : ''}。已經切出的植株要重切（照片上會標「改過」）。`)
  const nHand = t.photos.filter(p => p.by_hand).length
  const byRow = k => t.photos.filter(p => p.row === k)

  return (
    <details className="panel" open={t.rows.length > 0}>
      <summary><b>株號對照表</b> <span className="small muted">（選用）實驗中途重新分組、同一個位置換了別株時才需要 · {t.rows.length ? `${t.rows.length} 列` : '沒有用'}</span></summary>
      <p className="small" style={{ margin: '8px 0' }}>app 平常照「起始株號」幫每張照片的植株編號：同一個處理、同一天的照片一張接一張編下去。
        這只有在每次拍照、每張照片裡都是同一批植株時才對。如果實驗中途把植株重新分盤（例如接種後重新分成對照和接種兩盤），同一個位置就不再是同一株。
        這張表直接寫出<b>每一種照片裡，每個位置是哪一株</b>。照片會用第一個對得上的列；對不上任何一列的照片，照舊用起始株號。沒有填任何一列時，什麼都不會改變。</p>
      <PlantMapFigure />
      <p className="small muted">編號順序是這個實驗設定的順序（目前：{t.order_text}，在上面「植物排列與編號」改）。「資料夾包含」填照片所在資料夾路徑裡的一段文字，例如 CK、BC、T2/CK；日期用 2026-12-07 這種寫法，留白 = 不限；<b>「第幾張」平常留白</b>：處理、資料夾、日期通常就指定了唯一一張照片。只有當<b>同一個資料夾、同一天、同一個處理底下有兩張以上照片</b>時才填（例如 T3 那天拍成兩張 3 株：填 1 和 2）。填了數字卻對不到照片，多半是這一欄多填了。</p>
      <div className="tbl"><table className="mini">
        <thead><tr><th>#</th><th>處理</th><th>資料夾包含</th><th>從</th><th>到</th><th>第幾張</th><th>株號清單（照編號順序）</th><th>備註</th><th>對到</th><th /></tr></thead>
        <tbody>{rows.map((r, k) => {
          const hit = k < t.rows.length && JSON.stringify(asForm(t.rows[k])) === JSON.stringify(r) ? byRow(k) : null
          return <tr key={k}>
            <td>{k + 1}</td>
            {['light', 'folder', 'date_from', 'date_to', 'nth', 'numbers', 'note'].map(f => <td key={f}>
              <input className="txt" disabled={busy} style={{ width: f === 'numbers' ? 170 : f === 'nth' ? 50 : f.startsWith('date') ? 112 : f === 'note' ? 110 : 70 }}
                placeholder={{ light: '不限', folder: '不限', date_from: '不限', date_to: '不限', nth: '每張', numbers: '3, 4, 5, 6, 7, 12', note: '' }[f]}
                value={r[f]} onChange={e => set(k, f, e.target.value)} /></td>)}
            <td className="small">{hit == null ? <span className="muted">儲存後顯示</span> : hit.length ? <span title={hit.map(p => `${p.date} ${p.folder} ${p.filename}`).join('\n')}>
              {hit.length} 張{hit.some(p => p.numbers_ok === false) && <span className="warnc">（{hit.filter(p => p.numbers_ok === false).length} 張株數不符）</span>}</span>
              : <span className="warnc" title={t.rows[k]?.n_ignoring_nth ? '這個處理＋資料夾＋日期底下只有這麼多張照片，「第幾張」填的號碼超過了' : ''}>0 張{t.rows[k]?.n_ignoring_nth ? `：「第幾張」清空的話有 ${t.rows[k].n_ignoring_nth} 張` : ''}</span>}</td>
            <td><button className="ghost small" disabled={busy} onClick={() => setRows(rows.filter((_, i) => i !== k))} title="刪除這一列">✕</button></td>
          </tr>
        })}</tbody>
      </table></div>
      <div className="ctrl">
        <button className="ghost" disabled={busy} onClick={() => setRows([...rows, rows.length ? { ...rows[rows.length - 1], numbers: '', note: '' } : { ...EMPTY }])}>＋ 加一列</button>
        <button disabled={busy || !dirty} onClick={save}>儲存表格</button>
        <button disabled={busy || dirty || !t.rows.length && !t.photos.some(p => p.numbers && !p.by_hand)} title={dirty ? '先儲存表格' : ''} onClick={() => apply(false)}>套用到照片{t.n_to_apply ? `（${t.n_to_apply} 張要更新）` : ''}</button>
        {nHand > 0 && <button className="ghost" disabled={busy || dirty} onClick={() => window.confirm(`有 ${nHand} 張照片的株號清單是在照片上自己填的。用表格蓋過它們？`) && apply(true)}>連手填的 {nHand} 張也照表</button>}
        {busy && <span className="small muted">處理中…</span>}
      </div>
      <p className="small" style={{ margin: '4px 0 0' }}>
        {t.rows.length > 0 && <>{t.n_frames - t.n_unmatched} / {t.n_frames} 張照片對到表格{t.n_unmatched ? `，${t.n_unmatched} 張沒對到（照舊用起始株號）` : ''}。</>}
        {t.n_mismatch > 0 && <span className="warnc"> {t.n_mismatch} 張照片找到的株數和清單長度不同：多出來的植株編在清單最大號之後。打開那張照片看是不是少找或多找了一株。</span>}
        {msg && <span className="okmsg"> {msg}</span>}
      </p>
    </details>
  )
}

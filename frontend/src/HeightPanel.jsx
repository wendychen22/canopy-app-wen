import { useEffect, useState } from 'react'
import { api, num } from './lib.js'
import { HeightFigure } from './GuideFigures.jsx'

// 株高修正 (backend/heightcorr.py, fork v0.16.0.1): lengths and areas brought back to the plane of the ruler, from
// plant heights the person measured. Off by default; the *_cm columns never change, *_hc_* columns are added.
export default function HeightPanel({ exp, setErr, reload }) {
  const [o, setO] = useState(null)
  const [f, setF] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { api(`/api/exps/${exp.id}/height`).then(r => { setO(r); setF(null) }).catch(e => setErr(e.message)) }, [exp.id, exp.px_per_cm, setErr])
  if (!o) return null
  const s = o.settings
  const form = f ?? { camera_cm: s?.camera_cm ?? o.camera_from_scale ?? '', ruler_cm: s?.ruler_cm ?? 0, fraction: s?.fraction ?? 1, interpolate: s?.interpolate ?? true }
  const put = async body => {
    setBusy(true)
    try { const r = await api(`/api/exps/${exp.id}/height`, { method: 'PUT', body: JSON.stringify(body) }); setO(r); setF(null); setText(''); reload() } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  const nums = () => ({ camera_cm: +form.camera_cm || 0, ruler_cm: +form.ruler_cm || 0, fraction: +form.fraction || 1, interpolate: !!form.interpolate })
  return (
    <details className="panel" open={!!s?.on}>
      <summary><b>株高修正</b> <span className="small muted">（選用）植株離鏡頭越近看起來越大：用量好的株高把長度、面積換算回比例尺的平面 · {s?.on ? (o.ready ? `開著，${o.n_with_height} / ${o.n_plants} 株有株高` : '開著，但還缺比例尺') : '關'}</span></summary>
      <HeightFigure />
      {!o.scale && <p className="small warnc">這個實驗還沒有比例尺：先在上面設定比例尺，株高修正才有 cm 可以換算。</p>}
      <div className="ctrl">
        <label className="small">相機到黑布 <input className="txt num" type="number" min="10" style={{ width: 70 }} disabled={busy} value={form.camera_cm} onChange={e => setF({ ...form, camera_cm: e.target.value })} /> cm</label>
        <label className="small" title="量比例尺時，尺放在離黑布多高的地方（放在黑布上 = 0）">尺的高度 <input className="txt num" type="number" min="0" style={{ width: 56 }} disabled={busy} value={form.ruler_cm} onChange={e => setF({ ...form, ruler_cm: e.target.value })} /> cm</label>
        <label className="small" title="把葉片當成在多高：1 = 整株葉片都在株頂（修正最大）；蓮座型的葉片高低都有，較小的倍數可能比較接近。不同高度拍尺的實測之前，這是假設。">葉片高度 = 株高 × <input className="txt num" type="number" step="0.05" min="0.05" max="1" style={{ width: 56 }} disabled={busy} value={form.fraction} onChange={e => setF({ ...form, fraction: e.target.value })} /></label>
        <label className="chk small"><input type="checkbox" disabled={busy} checked={!!form.interpolate} onChange={e => setF({ ...form, interpolate: e.target.checked })} /> 沒量的日期用前後兩次內插</label>
        <button disabled={busy || !f} onClick={() => put(nums())}>儲存設定</button>
      </div>
      {o.example?.length > 0 && <p className="small muted">照現在的設定：株高 {o.example.map(x => `${x.height_cm} cm → 面積 × ${x.area_factor}`).join('，')}。</p>}
      <details className="rx" open={!s?.rows?.length}>
        <summary>株高表{s?.rows?.length ? `（${s.rows.length} 列）` : ''}</summary>
        {s?.rows?.length > 0 && <div className="tbl short"><table className="mini"><thead><tr><th>日期</th><th>處理</th><th>株號</th><th>株高 (cm)</th></tr></thead>
          <tbody>{s.rows.map((r, k) => <tr key={k}><td>{r.date}</td><td>{r.light}</td><td>{r.plant ?? '全部'}</td><td>{num(r.height_cm, 1)}</td></tr>)}</tbody></table></div>}
        <p className="small muted" style={{ margin: '6px 0' }}>從 Excel 複製含標題的表格貼上：「日期」「處理」「株高」，「株號」可有可無（沒有 = 這個處理那天的每一株用同一個株高）。貼上新表會取代舊的。</p>
        <textarea className="txt" rows={4} style={{ width: '100%', fontFamily: 'monospace' }} disabled={busy} placeholder={'日期\t處理\t株高\n2026-12-11\tT1\t13\n2026-12-11\tT3\t19'} value={text} onChange={e => setText(e.target.value)} />
        <div className="ctrl"><button disabled={busy || !text.trim()} onClick={() => put({ ...nums(), text })}>讀入株高</button></div>
      </details>
      <div className="ctrl">
        {s?.on ? <button className="ghost" disabled={busy} onClick={() => put({ on: false })}>關掉株高修正</button>
          : <button disabled={busy || !+form.camera_cm} onClick={() => put({ ...nums(), on: true })}>打開株高修正</button>}
        {s && <button className="ghost" disabled={busy} onClick={() => window.confirm('關掉並刪除株高修正的設定和株高表？') && api(`/api/exps/${exp.id}/height`, { method: 'DELETE' }).then(r => { setO(r); setF(null); reload() }).catch(e => setErr(e.message))}>刪除設定</button>}
      </div>
      {s?.on && o.ready && <p className="small">指標選單多了「（株高修正）」的選項，Excel 多了 _hc 結尾的欄。原本的 cm 數值不變。{o.n_with_height < o.n_plants && <span className="warnc"> {o.n_plants - o.n_with_height} 株那天沒有株高，沒有修正值{o.dates_without?.length ? `（日期：${o.dates_without.slice(0, 8).join('、')}）` : ''}。</span>}</p>}
    </details>
  )
}

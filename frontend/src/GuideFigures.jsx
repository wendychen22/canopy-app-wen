// Explanatory drawings of the guide page. They are schematics (fixed shapes, no data of the experiment);
// the measurement picture of each plant ("量測方式" tab) and "看光譜" show the real thing.

const ELL = '#3cc8ff'                                        // same blue as the ellipse on the measurement picture

// Four ellipses with the same long axis: what an eccentricity value looks like.
export function EccentricityFigure() {
  const rows = [[0, '正圓'], [0.6, '看起來還很圓'], [0.8, '明顯拉長'], [0.95, '細長']]
  const W = 640, a = 54
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} 182`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="離心率 0、0.6、0.8、0.95 的橢圓">
        {rows.map(([e, word], i) => {
          const cx = 80 + i * 160, cy = 78, b = a * Math.sqrt(1 - e * e)
          return <g key={e}>
            <ellipse cx={cx} cy={cy} rx={a} ry={b} fill="none" stroke={ELL} strokeWidth="2.5" />
            <line x1={cx - a} x2={cx + a} y1={cy} y2={cy} stroke={ELL} strokeWidth="1.2" />
            <line x1={cx} x2={cx} y1={cy - b} y2={cy + b} stroke={ELL} strokeWidth="1.2" />
            <text x={cx + a + 6} y={cy + 4} fontSize="12" fill="var(--muted)">a</text>
            <text x={cx} y={cy - b - 7} textAnchor="middle" fontSize="12" fill="var(--muted)">b</text>
            <text x={cx} y={152} textAnchor="middle" fontSize="14" fontWeight="700" fill="var(--text)">離心率 {e.toFixed(2)}</text>
            <text x={cx} y={171} textAnchor="middle" fontSize="12" fill="var(--muted)">b = a 的 {Math.round(Math.sqrt(1 - e * e) * 100)}%，{word}</text>
          </g>
        })}
      </svg></div>
      <figcaption>離心率 = √(1 − (b/a)²)。它在低的一端很不敏感：短軸只剩長軸的 80% 時才 0.60；範例照片細長那株是 0.82、緊密那株 0.38。</figcaption>
    </figure>
  )
}

// What each colour value runs from and to.
export function ColourFigure() {
  const hue = `linear-gradient(90deg, ${Array.from({ length: 13 }, (_, i) => `hsl(${i * 30} 85% 50%)`).join(', ')})`
  const rows = [
    ['色相 hue', hue, '0 紅', '179', [[30, '30 黃'], [60, '60 綠'], [90, '90 青'], [120, '120 藍'], [150, '150 洋紅']], 180],
    ['飽和度 saturation', 'linear-gradient(90deg, #7d7d7d, #2fbf3a)', '0 灰白', '255 鮮豔', [], 255],
    ['明度 L*', 'linear-gradient(90deg, #000, #fff)', '0 黑', '100 白', [], 100],
    ['綠紅軸 a*', 'linear-gradient(90deg, #00a878, #808080, #e0407a)', '− 偏綠', '+ 偏紅', [[50, '0']], 100],
    ['藍黃軸 b*', 'linear-gradient(90deg, #2f7de1, #808080, #e0c020)', '− 偏藍', '+ 偏黃', [[50, '0']], 100],
  ]
  return (
    <figure className="fig">
      <div className="cbars">{rows.map(([name, bg, lo, hi, ticks, max]) => <div key={name} className="cbarrow">
        <span className="cbarname">{name}</span>
        <div className="cbarbox">
          <div className="cbar" style={{ background: bg }} />
          <div className="cbarticks"><span style={{ left: 0 }}>{lo}</span>{ticks.map(([v, t]) => <span key={t} className="mid" style={{ left: `${v / max * 100}%` }}>{t}</span>)}<span style={{ right: 0 }}>{hi}</span></div>
        </div></div>)}</div>
      <figcaption>五個顏色數值各自從哪裡到哪裡（色條是示意）。每個數值都是這一株所有像素的平均。綠葉的色相大約在 35–60（範例照片兩株是 41 和 45），a* 是負的；變黃時色相下降、b* 上升，變紅紫時 a* 上升。</figcaption>
    </figure>
  )
}

// Regions of the spectrum the instrument covers (nm), used by the spectrum drawing and the strip on each index card.
const REGIONS = [[400, 500, '藍', '#5b93ff'], [500, 600, '綠', '#4fcf6f'], [600, 700, '紅', '#ff6b6b'], [700, 750, '紅邊', '#c58bff'], [750, 1000, '近紅外', '#9aa6a0']]
// A typical healthy green leaf (schematic shape, % reflectance) - not measured data.
const LEAF = [[400, 4], [405, 4], [430, 4.2], [450, 4.5], [475, 5], [500, 6.5], [520, 10.5], [540, 13.5], [555, 14], [570, 12], [600, 9], [630, 7], [660, 5], [680, 4.5], [690, 6],
  [700, 12], [715, 22], [730, 33], [745, 42], [760, 47], [770, 48.5], [800, 50], [850, 50.5], [900, 50], [940, 48.5], [970, 46], [980, 46], [1000, 47]]
const leafAt = nm => { const i = LEAF.findIndex(p => p[0] >= nm); if (i <= 0) return LEAF[0][1]; const [x0, y0] = LEAF[i - 1], [x1, y1] = LEAF[i]; return y0 + (y1 - y0) * (nm - x0) / (x1 - x0) }

export function SpectrumFigure({ bands = [] }) {
  const W = 720, H = 330, L = 50, R = 14, T = 34, B = 62, X0 = 390, X1 = 1000, YM = 60
  const x = nm => L + (W - L - R) * (nm - X0) / (X1 - X0), y = v => T + (H - T - B) * (1 - v / YM)
  // [text, where the text sits (nm, %), anchor, leader line from (nm, %) to (nm, %) or none]
  const notes = [['葉綠素吸收藍光', 450, 12.5, 'middle', [450, 6.3, 450, 11]], ['綠峰（所以葉子是綠的）', 548, 20.5, 'middle', [545, 15.6, 545, 18.6]],
    ['葉綠素吸收紅光', 638, 28.5, 'middle', [677, 6.5, 652, 26.5]], ['紅邊：反射率急升', 752, 27, 'start', [727, 28.5, 748, 28.5]],
    ['近紅外高原：葉片內部結構', 850, 55.5, 'middle', null], ['水吸收', 962, 36, 'middle', [971, 44.3, 965, 39.5]]]
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 820 }} role="img" aria-label="綠葉的典型反射光譜與儀器的 16 個波段（示意圖）">
        {REGIONS.map(([a, b, name, c]) => <g key={name}>
          <rect x={x(Math.max(a, X0))} width={x(b) - x(Math.max(a, X0)) - 2} y={T} height={H - T - B} fill={c} opacity=".09" />
          <rect x={x(Math.max(a, X0))} width={x(b) - x(Math.max(a, X0)) - 2} y={T - 6} height={4} rx={2} fill={c} />
          <text x={(x(Math.max(a, X0)) + x(b)) / 2} y={T - 12} textAnchor="middle" fontSize="12" fill="var(--text)">{name}</text></g>)}
        {[0, 20, 40, 60].map(v => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="var(--line)" />
          <text x={L - 8} y={y(v) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">{v}</text></g>)}
        <text x={14} y={(T + H - B) / 2} fontSize="12" fill="var(--muted)" transform={`rotate(-90 14 ${(T + H - B) / 2})`} textAnchor="middle">反射率 (%)</text>
        <path d={LEAF.map(([nm, v], k) => `${k ? 'L' : 'M'}${x(nm).toFixed(1)},${y(v).toFixed(1)}`).join(' ')} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />
        {bands.map(nm => <g key={nm}>
          <line x1={x(nm)} x2={x(nm)} y1={H - B} y2={H - B + 5} stroke="var(--muted)" />
          <circle cx={x(nm)} cy={y(leafAt(nm))} r="4.5" fill="var(--accent)" stroke="var(--card)" strokeWidth="2" />
          <text x={x(nm)} y={H - B + 9} fontSize="11" fill="var(--muted)" textAnchor="end" transform={`rotate(-55 ${x(nm)} ${H - B + 9})`}>{nm}</text></g>)}
        {notes.map(([t, nm, v, anchor, ln]) => <g key={t}>
          {ln && <line x1={x(ln[0])} y1={y(ln[1])} x2={x(ln[2])} y2={y(ln[3])} stroke="var(--muted)" strokeWidth="1" />}
          <text x={x(nm)} y={y(v)} textAnchor={anchor} fontSize="12" fill="var(--text)">{t}</text></g>)}
        <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--muted)">波長 (nm)</text>
      </svg></div>
      <figcaption><b>示意圖</b>：健康綠葉的典型反射光譜，圓點是這台儀器的 16 個波段。不是你的資料；你的資料在「④ 比較與匯出 → 看光譜」。指數就是拿其中幾個波段互相比：例如 NDVI 比的是紅光（低）和近紅外（高），葉綠素越多、葉片越健康，兩者差越大。</figcaption>
    </figure>
  )
}

// One line per index card: the instrument's bands along the spectrum, the ones this formula reads filled in.
export function BandStrip({ bands = [], used = [] }) {
  if (!bands.length || !used.length) return null
  const W = 280, L = 6, R = 6, X0 = 395, X1 = 990
  const x = nm => L + (W - L - R) * (nm - X0) / (X1 - X0)
  return (
    <svg className="bandstrip" viewBox={`0 0 ${W} 22`} width="100%" role="img" aria-label={`用到的波段：${used.join('、')} nm`}>
      <title>{`用到的波段：${used.join('、')} nm`}</title>
      {REGIONS.map(([a, b, name, c]) => <rect key={name} x={x(Math.max(a, X0))} width={x(Math.min(b, X1)) - x(Math.max(a, X0)) - 1.5} y={9} height={4} rx={2} fill={c} opacity=".55" />)}
      {bands.filter(nm => !used.includes(nm)).map(nm => <circle key={nm} cx={x(nm)} cy={11} r="2" fill="var(--muted)" />)}
      {used.map(nm => <circle key={nm} cx={x(nm)} cy={11} r="5.5" fill="var(--text)" stroke="var(--card)" strokeWidth="2" />)}
    </svg>
  )
}

// ---------------------------------------------------------------- fork canopy-app-wen (v0.16.0.1)

// 株號對照表: a list of plant numbers given to the positions of one photo in numbering order.
export function PlantMapFigure() {
  const nums = [3, 4, 5, 6, 7, 12]
  const W = 640, H = 176
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="株號清單照編號順序對到照片上的每個位置">
        <defs><marker id="pmArrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--muted)" /></marker></defs>
        <rect x="8" y="8" width="250" height="160" rx="10" fill="#202020" />
        {nums.map((n, i) => {
          const x = 52 + (i % 3) * 80, y = 54 + Math.floor(i / 3) * 74
          return <g key={n}><circle cx={x} cy={y} r="29" fill="#3f9b52" />
            <text x={x} y={y + 7} textAnchor="middle" fontSize="20" fontWeight="700" fill="#fff">{n}</text>
            <text x={x - 30} y={y - 24} fontSize="11" fill="#c8c8c8">{i + 1}</text></g>
        })}
        <path d="M28 20 H236 L28 96 H236" stroke="#f0c14b" strokeWidth="1.5" fill="none" strokeDasharray="5 4" markerEnd="url(#pmArrow)" opacity=".9" />
        <text x="290" y="44" fontSize="14" fontWeight="700" fill="var(--text)">株號清單：3, 4, 5, 6, 7, 12</text>
        <text x="290" y="72" fontSize="13" fill="var(--text)">照編號順序（虛線：每排由左到右、由上排到下排）</text>
        <text x="290" y="92" fontSize="13" fill="var(--text)">第 1 個位置給清單的第 1 個株號，依此類推。</text>
        <text x="290" y="124" fontSize="12" fill="var(--muted)">小字 = 位置，圓裡的大字 = 株號。</text>
        <text x="290" y="144" fontSize="12" fill="var(--muted)">接種前同一張照片可能是 1–6，接種後是 3, 4, 5, 6, 7, 12。</text>
      </svg></div>
      <figcaption>株號對照表的一列，就是一種照片的清單。照片會用第一個對得上的列（處理、資料夾、日期、第幾張）。植株比清單多時，多出來的編在清單最大號之後，並標示「株數不符」。</figcaption>
    </figure>
  )
}

// 植株分組表: the level belongs to the plant, so plant 7 is "CK" on every date, also before the inoculation.
export function FactorFigure() {
  const W = 640, H = 170, cols = [['12/04', '接種前'], ['12/07', '接種後'], ['12/13', '接種後']]
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="同一株在每個日期都屬於同一個分組">
        <text x="10" y="28" fontSize="13" fill="var(--muted)">植株分組表</text>
        <rect x="10" y="38" width="160" height="70" rx="6" fill="none" stroke="var(--line)" />
        {[['處理', '株號', '接種'], ['T2', '2-7', 'CK'], ['T2', '2-8', 'BC']].map((r, i) => r.map((c, j) => <text key={`${i}${j}`} x={22 + j * 52} y={58 + i * 22} fontSize="13" fontWeight={i ? 400 : 700} fill="var(--text)">{c}</text>))}
        {cols.map(([d, w], k) => {
          const x = 220 + k * 140
          return <g key={d}>
            <text x={x + 55} y="28" textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--text)">{d}</text>
            <text x={x + 55} y="46" textAnchor="middle" fontSize="12" fill="var(--muted)">{w}</text>
            <rect x={x} y="58" width="110" height="30" rx="15" fill="#3f9b52" opacity=".25" />
            <text x={x + 55} y="78" textAnchor="middle" fontSize="13" fill="var(--text)">2-7 → T2·CK</text>
            <rect x={x} y="98" width="110" height="30" rx="15" fill="#d95926" opacity=".25" />
            <text x={x + 55} y="118" textAnchor="middle" fontSize="13" fill="var(--text)">2-8 → T2·BC</text>
          </g>
        })}
        <text x="220" y="156" fontSize="12" fill="var(--muted)">分組跟著植株走，不跟著照片或盤子：接種前的日期也用同一個組別，才看得到同一株從頭到尾的變化。</text>
      </svg></div>
      <figcaption>選了「依植株分組表的欄位分組」後，比較、生長曲線和 Excel 的組別都是「處理·該欄的值」。表裡沒有的植株不算進這些組別。</figcaption>
    </figure>
  )
}

// 相對基線的 Δ: every plant minus its own mean over the baseline dates.
export function BaselineFigure() {
  const W = 640, H = 200, L = 50, T = 20, B = 40, R = 20
  const days = [-4, -2, 0, 1, 2, 3, 4, 5, 6, 7]
  const x = d => L + (W - L - R) * (d + 4) / 11, y = v => T + (H - T - B) * (1 - (v + 0.06) / 0.12)
  const ck = days.map(d => [d, 0.002 * Math.sin(d)]), bc = days.map(d => [d, d <= 0 ? 0.003 * Math.cos(d) : -0.035 * Math.min(d, 2) / 2 * (d > 4 ? (8 - d) / 4 : 1)])
  const line = pts => pts.map(([d, v], k) => `${k ? 'L' : 'M'}${x(d).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="相對基線的變化：基線日期的平均當作 0">
        <rect x={x(-4) - 8} y={T} width={x(-2) - x(-4) + 16} height={H - T - B} fill="var(--accent)" opacity=".1" />
        <text x={(x(-4) + x(-2)) / 2} y={T + 14} textAnchor="middle" fontSize="12" fill="var(--text)">基線日期</text>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} stroke="var(--muted)" strokeDasharray="4 3" />
        <text x={L - 6} y={y(0) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">Δ 0</text>
        <line x1={x(0)} x2={x(0)} y1={T} y2={H - B} stroke="var(--line)" />
        <text x={x(0)} y={H - B + 30} textAnchor="middle" fontSize="12" fill="var(--muted)">接種日</text>
        {days.map(d => <text key={d} x={x(d)} y={H - B + 15} textAnchor="middle" fontSize="11" fill="var(--muted)">{d}</text>)}
        <path d={line(ck)} fill="none" stroke="#3987e5" strokeWidth="2.2" />
        <path d={line(bc)} fill="none" stroke="#d95926" strokeWidth="2.2" />
        <text x={x(7) + 4} y={y(ck[ck.length - 1][1]) - 6} fontSize="12" fill="#3987e5" textAnchor="end">CK</text>
        <text x={x(2)} y={y(-0.035) + 18} fontSize="12" fill="#d95926" textAnchor="middle">BC</text>
      </svg></div>
      <figcaption><b>示意圖</b>：每一株先減掉自己在基線日期的平均，所以接種前各組都在 0 附近，接種後偏離 0 多少一眼就看得出來；植株本來的大小、顏色差異（例如光源造成的）不會混進來。橫軸下面的數字是接種後天數（dpi）。</figcaption>
    </figure>
  )
}

// 株高修正: a leaf nearer to the camera looks larger; the side view of camera, ruler plane and leaf height.
export function HeightFigure() {
  const W = 640, H = 210
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="側面示意：相機、尺的平面和葉片的高度">
        <rect x="150" y="10" width="44" height="22" rx="4" fill="var(--muted)" /><text x="204" y="26" fontSize="13" fill="var(--text)">相機</text>
        <line x1="172" y1="32" x2="60" y2="186" stroke="var(--line)" /><line x1="172" y1="32" x2="284" y2="186" stroke="var(--line)" />
        <rect x="20" y="186" width="310" height="8" fill="#202020" /><text x="20" y="208" fontSize="12" fill="var(--muted)">黑布（尺放在這裡時 r = 0）</text>
        <path d="M120 186 C120 130 224 130 224 186" fill="#3f9b52" opacity=".55" />
        <line x1="96" y1="128" x2="248" y2="128" stroke="#f0c14b" strokeWidth="2" strokeDasharray="5 4" />
        <text x="254" y="132" fontSize="12" fill="var(--text)">z = 株高 × 倍數</text>
        <line x1="40" y1="32" x2="40" y2="186" stroke="var(--text)" markerStart="url(#hfA)" markerEnd="url(#hfA)" /><text x="30" y="110" fontSize="13" textAnchor="end" fill="var(--text)">D</text>
        <defs><marker id="hfA" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto-start-reverse"><path d="M0,0 L8,4 L0,8 z" fill="var(--text)" /></marker></defs>
        <text x="360" y="60" fontSize="13" fill="var(--text)">比例尺只在尺的平面準確。</text>
        <text x="360" y="84" fontSize="13" fill="var(--text)">高度 z 的葉片看起來放大</text>
        <text x="360" y="104" fontSize="13" fill="var(--text)">(D − r) ÷ (D − z) 倍，面積是平方。</text>
        <text x="360" y="136" fontSize="12" fill="var(--muted)">例：D = 70、r = 0、z = 19 cm →</text>
        <text x="360" y="154" fontSize="12" fill="var(--muted)">面積看起來大 (70/51)² ≈ 1.88 倍</text>
      </svg></div>
      <figcaption><b>示意圖</b>：株高修正把長度乘上 (D − z) ÷ (D − r)、面積乘上它的平方。它假設相機正上方往下拍、整株葉片都在 z 這個高度；蓮座型植株的葉片高低不一，所以是近似。用尺放在不同高度拍幾張照片，可以實測這台儀器的 D，也能確認儀器的「植株高度」設定有沒有已經做過補償。</figcaption>
    </figure>
  )
}

// 第 10、90 百分位: the pixel values of one plant; a spot on 15 % of the pixels moves p90 all the way, the mean a little.
export function PercentileFigure() {
  const W = 640, H = 190, L = 40, R = 20, T = 24, B = 44
  const x = v => L + (W - L - R) * (v - 5) / 13                     // R680 in %, 5-18
  const bars = [[7.4, 10], [7.8, 50], [8.2, 60], [8.6, 30], [15.6, 6], [16, 14], [16.4, 6]]        // healthy around 8 %, a spot around 16 %
  const y = n => T + (H - T - B) * (1 - n / 64)
  const mark = (v, t, c, dy = 0) => <g><line x1={x(v)} x2={x(v)} y1={T - 4} y2={H - B} stroke={c} strokeWidth="2" strokeDasharray={t === '平均' ? '' : '5 3'} />
    <text x={x(v)} y={T - 8 + dy} textAnchor="middle" fontSize="12" fill={c}>{t}</text></g>
  return (
    <figure className="fig">
      <div className="figscroll"><svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 700 }} role="img" aria-label="一株的像素分布：平均、第 10 和第 90 百分位">
        {bars.map(([v, n]) => <rect key={v} x={x(v) - 9} width="18" y={y(n)} height={H - B - y(n)} fill={v > 12 ? '#d95926' : '#3f9b52'} opacity=".75" />)}
        <line x1={L} x2={W - R} y1={H - B} y2={H - B} stroke="var(--line)" />
        {[6, 8, 10, 12, 14, 16].map(v => <text key={v} x={x(v)} y={H - B + 16} textAnchor="middle" fontSize="11" fill="var(--muted)">{v}</text>)}
        <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--muted)">這一株每個像素的 R680（%）</text>
        {mark(7.6, 'p10', 'var(--muted)')}{mark(9.2, '平均', 'var(--text)')}{mark(16, 'p90', '#d95926')}
        <text x={x(16) - 30} y={y(30)} fontSize="12" textAnchor="end" fill="#d95926">病斑 15% 的像素</text>
      </svg></div>
      <figcaption><b>示意圖</b>：健康組織的 R680 約 8%，病斑處加倍。病斑佔 15% 的像素時，平均只從 8 升到約 9.2，p90 卻整個移到病斑的 16%。病斑不到 10% 的像素時，p90 還落在健康組織上，看不出來；那時要看標準差或指數圖。</figcaption>
    </figure>
  )
}

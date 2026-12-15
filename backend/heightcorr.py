"""Height-corrected sizes (fork canopy-app-wen, v0.16.0.1): lengths and areas brought back to the plane they would
have if the leaves lay where the scale was measured.

Why. The scale (px/cm) holds only in the plane of the ruler. The camera looks down from a fixed height, so a leaf
nearer to it looks larger: in the same experiment a tall treatment looks bigger than it is next to a short one
(calib.height_bias says by how much). The heights are typed or pasted by the person (measured with a ruler); the app
cannot see them.

The correction (a pinhole camera looking straight down):
    D = camera to the cloth (cm)      r = height of the ruler plane above the cloth (cm)
    h = plant height that day (cm)    z = fraction x h  = the height taken as "where the leaves are"
    length_hc = length_cm x (D - z) / (D - r)          area_hc = area_cm2 x ((D - z) / (D - r))^2
fraction = 1 puts every leaf at the top of the plant (largest correction); a rosette has leaves at every height, so a
smaller fraction may be closer. Which one is right is not known without photographs of a ruler at several heights
(the plan of the fork, section B). Every plant without a height that day gets no corrected value.

Heights. exp["height_correction"]["rows"] = [dict(date, light, plant, height_cm)]; plant None = every plant of that
treatment on that date. A plant's height on a date: its own row, else its treatment's row, else (interpolate=True)
straight-line interpolation between the nearest earlier and later dates that have one (never beyond them).

Nothing changes unless the option is on (exp["height_correction"]["on"]); the *_cm columns stay as they are and the
corrected ones are added beside them (<trait>_hc_cm, <trait>_hc_cm2).
"""
import datetime
import re

import harvest
import plantfactors
import store
from traits import PX_POWER, TRAIT_LABELS

DEFAULT = dict(on=False, camera_cm=None, ruler_cm=0.0, fraction=1.0, interpolate=True, rows=[])
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def get(e):
    s = e.get("height_correction")
    return dict(DEFAULT, **s) if s else None


def keys():
    """{corrected column: (base column, power)} for every length / area trait."""
    out = {}
    for k, pw in PX_POWER.items():
        out[f"{k}_hc_cm{2 if pw == 2 else ''}"] = (f"{k}_cm{2 if pw == 2 else ''}", pw)
    return out


def labels():
    return {f"{k}_hc": f"{TRAIT_LABELS.get(k, k)}（株高修正）" for k in PX_POWER}


def parse_rows(text):
    """Pasted table -> rows. Header: 日期 / date, 處理 / treatment, 株號 / plant (optional), 株高 / height."""
    header, body = plantfactors.parse_text(text)
    find = lambda words: next((j for j, h in enumerate(header) if str(h).strip().lower() in words), None)
    jd, jl = find(("日期", "date")), find(("處理", "光源", "treatment", "light"))
    jp, jh = find(("株號", "plant", "植株")), find(("株高", "高度", "height", "株高(cm)", "株高 (cm)", "height_cm"))
    if jd is None or jl is None or jh is None:
        raise ValueError("標題要有「日期」「處理」「株高」（「株號」可有可無：沒有 = 這個處理那天的每一株）")
    rows = []
    for n, r in enumerate(body, 2):
        cell = lambda j: (r[j].strip() if j is not None and j < len(r) else "")
        d = cell(jd).replace("/", "-")
        if not _DATE.match(d):
            raise ValueError(f"第 {n} 列的日期「{cell(jd)}」看不懂：請用 2026-12-11 這種寫法")
        try:
            h = float(cell(jh))
        except ValueError:
            raise ValueError(f"第 {n} 列的株高「{cell(jh)}」不是數字")
        p = plantfactors._plant_no(cell(jp)) if cell(jp) else None
        rows.append(dict(date=d, light=cell(jl)[:40], plant=p, height_cm=h))
    return rows


def save(eid, on=None, camera_cm=None, ruler_cm=None, fraction=None, interpolate=None, text=None, clear_rows=False):
    with store.lock(eid):
        e = store.load_exp(eid)
        s = get(e) or dict(DEFAULT)
        if camera_cm is not None:
            s["camera_cm"] = float(camera_cm) if camera_cm else None
        if ruler_cm is not None:
            s["ruler_cm"] = float(ruler_cm)
        if fraction is not None:
            s["fraction"] = float(fraction)
        if interpolate is not None:
            s["interpolate"] = bool(interpolate)
        if clear_rows:
            s["rows"] = []
        if text is not None and text.strip():
            s["rows"] = parse_rows(text)
        if on is not None:
            s["on"] = bool(on)
        if s["camera_cm"] is not None and not (10 <= s["camera_cm"] <= 1000):
            raise ValueError("相機到黑布的距離要在 10–1000 cm 之間")
        if not (0 <= s["ruler_cm"] < (s["camera_cm"] or 1e9)):
            raise ValueError("尺所在平面的高度要 ≥ 0，而且低於相機")
        if not (0 < s["fraction"] <= 1):
            raise ValueError("「葉片高度 = 株高的幾倍」要在 0–1 之間")
        for r in s["rows"]:
            if not (0 <= r["height_cm"] < (s["camera_cm"] or 1e9)):
                raise ValueError(f"株高 {r['height_cm']} cm 不合理（要 ≥ 0，而且低於相機）")
        if s["on"] and not s["camera_cm"]:
            raise ValueError("要先填相機到黑布的距離，才能打開株高修正")
        e["height_correction"] = s
        store.save_exp(e)
    return overview(eid)


def off(eid):
    """Turn the option off and forget its settings (the experiment is as if it had never had it)."""
    with store.lock(eid):
        e = store.load_exp(eid)
        e.pop("height_correction", None)
        store.save_exp(e)
    return overview(eid)


def _day(d):
    try:
        return datetime.date.fromisoformat(d).toordinal()
    except (TypeError, ValueError):
        return None


def height_of(s):
    """A function meta -> (height cm, how) or (None, why) for the settings s."""
    exact, by_light = {}, {}
    for r in s["rows"]:
        key = (harvest.norm(r["light"]), r["plant"])
        (exact if r["plant"] is not None else by_light).setdefault(key, {})[r["date"]] = r["height_cm"]

    def at(series, day):
        if day is None or not series:
            return None
        pts = sorted((_day(d), h) for d, h in series.items() if _day(d) is not None)
        for d, h in pts:
            if d == day:
                return h
        if not s["interpolate"]:
            return None
        before = [p for p in pts if p[0] < day]
        after = [p for p in pts if p[0] > day]
        if not before or not after:
            return None
        (d0, h0), (d1, h1) = before[-1], after[0]
        return h0 + (h1 - h0) * (day - d0) / (d1 - d0)

    def f(m):
        m = m or {}
        if not m.get("light") or not m.get("date"):
            return None, "沒有處理或日期"
        day, l = _day(m["date"]), harvest.norm(m["light"])
        if m.get("plant") is not None:
            h = at(exact.get((l, int(m["plant"]))), day)
            if h is not None:
                return h, "plant"
        h = at(by_light.get((l, None)), day)
        if h is not None:
            return h, "treatment"
        return None, "那天沒有株高"
    return f


def augment(e):
    """A function (meta, values) -> values with the corrected columns added; values unchanged when the option is
    off, there is no scale, or the plant has no height that day."""
    s = get(e)
    if not s or not s["on"] or not s["camera_cm"] or not e.get("px_per_cm"):
        return lambda m, v: v
    hof = height_of(s)
    D, r = float(s["camera_cm"]), float(s["ruler_cm"])

    def f(m, v):
        h, _ = hof(m)
        if h is None:
            return v
        k = (D - s["fraction"] * h) / (D - r)
        out = dict(v)
        for col, (base, pw) in keys().items():
            if v.get(base) is not None:
                out[col] = round(v[base] * k ** pw, 4)
        out["hc_plant_height"] = round(h, 2)
        out["hc_length_factor"] = round(k, 5)
        return out
    return f


def overview(eid):
    e = store.load_exp(eid)
    s = get(e)
    if not s:
        return dict(settings=None, ready=False, scale=bool(e.get("px_per_cm")),
                    camera_from_scale=(e.get("scale") or {}).get("camera_distance_cm"), n_plants=0, n_with_height=0)
    hof = height_of(s)
    recs = [r for r in store.list_imgs(eid) if r.get("traits") and not r.get("excluded")]
    got = [hof(store.image_meta(r))[0] for r in recs]
    return dict(settings=s, ready=bool(s["on"] and s["camera_cm"] and e.get("px_per_cm")), scale=bool(e.get("px_per_cm")),
                camera_from_scale=(e.get("scale") or {}).get("camera_distance_cm"),
                n_plants=len(recs), n_with_height=sum(1 for h in got if h is not None),
                dates_without=sorted({store.image_meta(r).get("date") or "" for r, h in zip(recs, got) if h is None})[:40],
                example=[dict(height_cm=h, area_factor=round(((s["camera_cm"] - s["fraction"] * h) / (s["camera_cm"] - s["ruler_cm"])) ** 2, 3))
                         for h in (5, 10, 15, 20) if s["camera_cm"] and s["fraction"] * h < s["camera_cm"]])


FORMULA = ("株高修正（修改版 v0.16.0.1）：長度_hc = 長度(cm) × (D − z) ÷ (D − r)，面積_hc = 面積(cm²) × ((D − z) ÷ (D − r))²；"
           "D = 相機到黑布的距離，r = 量比例尺時尺所在平面離黑布的高度，z = 葉片高度 = 株高 × 設定的倍數。"
           "假設相機正上方往下拍、整株葉片都在 z 這個高度（蓮座型植株的葉片高低不一，所以這是近似）；株高是人工量的，沒有量的日期用前後兩次內插，不往外推。")

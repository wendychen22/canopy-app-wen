"""Plant factor table (fork canopy-app-wen, v0.16.0.1): what was done to each plant besides its treatment.

Why. The app has one field for the treatment of a plant (meta "light", e.g. the light recipe). An experiment can have
more than one factor: an inoculation (control / inoculated), how it was inoculated, a spore concentration, a volume.
Those belong to the plant, not to the photo: the same plant may stand in another tray, next to other plants, on
another date.

What. One table per experiment, exp["plant_factors"]:
    columns   [dict(key, kind, unit, notes)]   key = the column header as the person wrote it ("接種", "濃度");
              kind = "category" (a few named levels: CK / BC) or "number" (a measured amount, with its unit);
              notes = {level: one line saying what it is} ("M1": "孢子懸浮液 + Tween 20")
    rows      [dict(batch, light, plant, values={key: value})]   one per plant; batch blank = every batch
The rows are found again by batch + treatment + plant number, spelled loosely the way the harvest table is
("T2" = "t-2" = "T02"; harvest.norm). Nothing in the app names a factor or its levels: they come from the table.

Grouping (exp["factor_group"] = one category column, or absent): the treatment of every plant is then read as
"<treatment>·<level>" in the comparison of conditions (store.autolabel), the growth curves and the Excel tables by
date. A plant keeps its level on every date, also on the dates before the factor was applied, so its whole history
can be compared. Without the table, or without a grouping, nothing changes.
"""
import csv
import io
import re

import harvest
import store

KINDS = ("category", "number")
SEP = "·"
MAX_ROWS, MAX_COLS = 5000, 20
ROLE_WORDS = {
    "batch": ("批次", "batch", "run", "批"),
    "light": ("處理", "光源", "光照", "燈架", "treatment", "light", "trt"),
    "plant": ("株號", "植株", "plant", "plant id", "plant_id", "id", "編號", "株"),
}


def _role(h):
    t = re.sub(r"\s+", " ", str(h or "").strip().lower())
    for role, words in ROLE_WORDS.items():
        if t in words:
            return role
    return None


def _key(h):
    k = re.sub(r"[^\w .:+%()/-]", "", str(h or "").strip())[:30].strip()
    if not k:
        raise ValueError("有一個欄位沒有名稱")
    return k


def parse_text(text):
    """Rows pasted from a spreadsheet (tab-separated) or a CSV file -> (header, rows of strings)."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not text.strip():
        raise ValueError("表格是空的：從 Excel 複製含標題的整個表格貼上")
    first = text.split("\n", 1)[0]
    delim = "\t" if "\t" in first else ("," if first.count(",") >= first.count(";") else ";")
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim)]
    rows = [r for r in rows if any(r)]
    return rows[0], rows[1:]


def _plant_no(v):
    """'7' / '2-7' / 'T2-07' / '第7株' -> 7 (the last number of the cell)."""
    m = re.findall(r"\d+", str(v or ""))
    return int(m[-1]) if m else None


def build(text, kinds=None, units=None, notes=None, fixed_light=None):
    """The stored table from pasted text. The header must name the treatment and the plant number columns (any of
    ROLE_WORDS); a batch column is optional; every other column is a factor. kinds / units / notes: {key: ...} from
    the page (otherwise: a column whose values are all numbers is "number", the rest "category")."""
    header, body = parse_text(text)
    roles, cols = {}, []
    for j, h in enumerate(header):
        r = _role(h)
        if r and r not in roles:
            roles[r] = j
        elif str(h).strip():
            cols.append((j, _key(h)))
    if "plant" not in roles:
        raise ValueError("找不到株號欄：標題要有「株號」或 plant")
    if "light" not in roles and not fixed_light:
        raise ValueError("找不到處理欄：標題要有「處理」「光源」或 treatment")
    if not cols:
        raise ValueError("除了處理和株號，至少還要有一個分組欄位（例如「接種」）")
    if len(cols) > MAX_COLS or len(body) > MAX_ROWS:
        raise ValueError(f"最多 {MAX_COLS} 個分組欄位、{MAX_ROWS} 列")
    keys = [k for _, k in cols]
    if len(set(keys)) != len(keys):
        raise ValueError("分組欄位的名稱重複了")
    rows, seen = [], set()
    for n, r in enumerate(body, 2):
        cell = lambda j: r[j] if j is not None and j < len(r) else ""
        plant = _plant_no(cell(roles["plant"]))
        light = (cell(roles.get("light")) or fixed_light or "").strip()
        if plant is None or not light:
            raise ValueError(f"第 {n} 列沒有{'株號' if plant is None else '處理'}")
        batch = cell(roles.get("batch")).strip() or None
        key = (harvest.norm(batch or ""), harvest.norm(light), plant)
        if key in seen:
            raise ValueError(f"第 {n} 列和前面重複：{light} 第 {plant} 株")
        seen.add(key)
        rows.append(dict(batch=batch, light=light[:40], plant=plant, values={k: cell(j)[:60] for j, k in cols if cell(j)}))
    columns = []
    for k in keys:
        vals = [r["values"][k] for r in rows if k in r["values"]]
        guess = "number" if vals and all(_num(v) is not None for v in vals) else "category"
        kind = (kinds or {}).get(k) or guess
        if kind not in KINDS:
            raise ValueError(f"「{k}」的類型要是 category 或 number")
        if kind == "number":
            bad = [v for v in vals if _num(v) is None]
            if bad:
                raise ValueError(f"「{k}」設成數值，但有不是數字的格子：{bad[0]}")
        levels = sorted(set(vals), key=lambda v: (_num(v) is None, _num(v) or 0, v))
        columns.append(dict(key=k, kind=kind, unit=((units or {}).get(k) or "").strip()[:20] or None,
                            levels=levels, notes={lv: str(t).strip()[:120] for lv, t in ((notes or {}).get(k) or {}).items() if lv in levels and str(t).strip()}))
    return dict(columns=columns, rows=rows)


def _num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def get(e):
    return e.get("plant_factors") or None


def save(eid, table):
    with store.lock(eid):
        e = store.load_exp(eid)
        if table:
            e["plant_factors"] = table
            if e.get("factor_group") and e["factor_group"] not in category_keys(table):
                e.pop("factor_group", None)
        else:
            e.pop("plant_factors", None)
            e.pop("factor_group", None)
        store.save_exp(e)
    relabel(eid)
    return overview(eid)


def edit_column(eid, key, kind=None, unit=None, notes=None):
    """Change how one column reads: its kind, its unit, the line that explains each level."""
    with store.lock(eid):
        e = store.load_exp(eid)
        t = get(e)
        col = next((c for c in (t or {}).get("columns", []) if c["key"] == key), None)
        if not col:
            raise KeyError(key)
        if kind is not None:
            if kind not in KINDS:
                raise ValueError("類型要是 category 或 number")
            if kind == "number" and any(_num(v) is None for v in col["levels"]):
                raise ValueError(f"「{key}」有不是數字的格子，不能設成數值")
            col["kind"] = kind
        if unit is not None:
            col["unit"] = unit.strip()[:20] or None
        if notes is not None:
            col["notes"] = {lv: str(tx).strip()[:120] for lv, tx in notes.items() if lv in col["levels"] and str(tx).strip()}
        if e.get("factor_group") and e["factor_group"] not in category_keys(t):
            e.pop("factor_group", None)
        e["plant_factors"] = t
        store.save_exp(e)
    relabel(eid)
    return overview(eid)


def category_keys(t):
    return [c["key"] for c in (t or {}).get("columns", []) if c["kind"] == "category"]


def set_group(eid, key):
    with store.lock(eid):
        e = store.load_exp(eid)
        if key:
            if key not in category_keys(get(e)):
                raise ValueError(f"「{key}」不是植株分組表裡的類別欄位")
            e["factor_group"] = key
        else:
            e.pop("factor_group", None)
        store.save_exp(e)
    relabel(eid)
    return overview(eid)


def relabel(eid):
    """The conditions of the comparison step were made from the folder naming (store.autolabel): make them again so
    they carry (or no longer carry) the factor level. Conditions a person typed by hand stay."""
    e = store.load_exp(eid)
    if e.get("label_scheme") or e.get("factor_group") or any(r.get("condition_source") == "auto" for r in store.list_imgs(eid)):
        store.autolabel(eid, apply=True, overwrite=False)


def lookup(e):
    """A function meta -> {key: value} for the plants of experiment e (empty dict when the plant has no row)."""
    t = get(e)
    if not t:
        return lambda m: {}
    exact, any_batch = {}, {}
    for r in t["rows"]:
        k = (harvest.norm(r["light"]), int(r["plant"]))
        if r.get("batch"):
            exact[(harvest.norm(r["batch"]),) + k] = r["values"]
        else:
            any_batch[k] = r["values"]

    def f(m):
        m = m or {}
        if not m.get("light") or m.get("plant") is None:
            return {}
        k = (harvest.norm(m["light"]), int(m["plant"]))
        return exact.get((harvest.norm(m.get("batch") or ""),) + k) or any_batch.get(k) or {}
    return f


def group_label(e, look=None):
    """A function meta -> the treatment as compared: "<light>" without a grouping, "<light>·<level>" with one, None
    when the experiment groups by a factor and this plant has no level in the table."""
    key = e.get("factor_group")
    if not key or not get(e):
        return lambda m: (m or {}).get("light")
    look = look or lookup(e)

    def f(m):
        if not (m or {}).get("light"):
            return None
        v = look(m).get(key)
        return f"{m['light']}{SEP}{v}" if v else None
    return f


def overview(eid):
    """What the page shows: the table, its columns and which rows find a plant of the experiment."""
    e = store.load_exp(eid)
    t = get(e)
    look = lookup(e)
    pl = harvest.plants(eid)
    have = {(harvest.norm(p["light"]), int(p["plant"])) for p in pl.values()}
    found = sum(1 for p in pl.values() if look(dict(batch=p["batch"], light=p["light"], plant=p["plant"])))
    rows_missing = [dict(light=r["light"], plant=r["plant"], batch=r.get("batch")) for r in (t or {}).get("rows", [])
                    if (harvest.norm(r["light"]), int(r["plant"])) not in have]
    return dict(table=t, group=e.get("factor_group"), sep=SEP, n_plants=len(pl), n_plants_found=found,
                plants_missing=[dict(batch=p["batch"], light=p["light"], plant=p["plant"]) for p in pl.values()
                                if not look(dict(batch=p["batch"], light=p["light"], plant=p["plant"]))][:200],
                rows_missing=rows_missing[:200])


def export_cols(e):
    """{column name in per_plant: key} for the Excel per_plant sheet."""
    return {f"fac_{c['key']}": c["key"] for c in (get(e) or {}).get("columns", [])}


def how_rows(e):
    """Rows of the Excel how_measured sheet for the factor columns."""
    out = []
    for c in (get(e) or {}).get("columns", []):
        lv = "；".join(f"{k} = {v}" for k, v in c["notes"].items())
        out.append(dict(column=f"fac_{c['key']}", name=f"植株分組表：{c['key']}", unit=c.get("unit") or "",
                        meaning="使用者在「植株分組表」裡給每一株填的值（" + ("類別" if c["kind"] == "category" else "數值") + "）" + (f"。{lv}" if lv else ""),
                        how_measured="不是量出來的：依批次＋處理＋株號從植株分組表對到每一株；同一株每個日期都一樣",
                        formula="", caveat="表裡沒有的植株留空"))
    return out

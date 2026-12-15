"""Plant numbers from a table (fork canopy-app-wen, v0.16.0.1): which plants a photo shows, position by position.

Why. The app knows a plant by batch + treatment + plant number, and numbers the plants of a photo from a start number
in reading order (folders.py: the photos of one batch + date + treatment one after the other). That follows the same
plant only while every photo always holds the same plants. In an experiment where the plants are put together in new
groups part way (an inoculation: the plants of one light are sorted again into a control and an inoculated tray), the
position on the photo no longer says which plant it is, and the numbers would follow the position, not the plant.

What. A table kept in the experiment (exp["plant_maps"]), one row per kind of photo:
    treatment     the photo's treatment (frame meta "light"), as written there; blank = any
    folder        text that the photo's folder path contains ("CK", "BC", "T2/CK"); blank = any
    date_from     first date the row holds for (YYYY-MM-DD); blank = from the start
    date_to       last date; blank = to the end
    nth           the n-th photo (capture order) of the same folder + date + treatment; blank / 0 = any
    numbers       the plant numbers of the photo in reading order (the experiment's numbering order, e.g. row by row,
                  left to right): "3, 4, 5, 6, 7, 12"
    note          free text
A photo takes the first row that fits it. apply() writes the row's numbers into the photo (frame meta
plant_numbers, see frames._number) and renumbers its plants; the cut-outs made before become out of date and are cut
again from the frames page. A photo with plants beyond its list, or fewer, is reported (frames.summary numbers_ok).
Nothing changes in an experiment without the table: the photos keep their start numbers.
"""
import re

import frames
import folders
import seg_frame
import store

FIELDS = ("light", "folder", "date_from", "date_to", "nth", "numbers", "note")
MAX_ROWS = 400
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def get_rows(e):
    return [dict(r) for r in (e.get("plant_maps") or [])]


def _date(v, what, k):
    v = (str(v).strip() if v is not None else "").replace("/", "-")
    if v and not _DATE.match(v):
        raise ValueError(f"第 {k} 列的{what}「{v}」看不懂：請用 2026-12-07 這種寫法")
    return v or None


def clean_row(r, k):
    light = (str(r.get("light") or "").strip())[:40] or None
    folder = (str(r.get("folder") or "").strip().replace("\\", "/"))[:120] or None
    d0, d1 = _date(r.get("date_from"), "開始日期", k), _date(r.get("date_to"), "結束日期", k)
    if d0 and d1 and d0 > d1:
        raise ValueError(f"第 {k} 列的開始日期在結束日期之後")
    try:
        nth = int(r.get("nth") or 0)
    except (TypeError, ValueError):
        raise ValueError(f"第 {k} 列的「第幾張」要是數字（空白 = 每一張）")
    if not (0 <= nth <= 50):
        raise ValueError(f"第 {k} 列的「第幾張」要在 1–50 之間（空白 = 每一張）")
    try:
        numbers = frames.clean_numbers(r.get("numbers"))
    except ValueError as ex:
        raise ValueError(f"第 {k} 列：{ex}")
    if not numbers:
        raise ValueError(f"第 {k} 列沒有株號清單")
    return dict(light=light, folder=folder, date_from=d0, date_to=d1, nth=nth or None, numbers=numbers,
                note=(str(r.get("note") or "").strip())[:200] or None)


def nth_of(recs):
    """{frame id: n}: place of every photo among the photos of the same folder + date + treatment, in capture order."""
    out, groups = {}, {}
    for r in recs:
        groups.setdefault((folders.folder_of(r), r["meta"].get("date") or "", r["meta"].get("light") or ""), []).append(r)
    for rs in groups.values():
        for k, r in enumerate(sorted(rs, key=folders._order), 1):
            out[r["id"]] = k
    return out


def fits(row, rec, nth):
    m = rec["meta"]
    if row.get("light") and (m.get("light") or "").strip().lower() != row["light"].lower():
        return False
    if row.get("folder") and row["folder"].lower() not in folders.folder_of(rec).lower():
        return False
    d = m.get("date") or ""
    if (row.get("date_from") or row.get("date_to")) and not d:
        return False
    if row.get("date_from") and d < row["date_from"]:
        return False
    if row.get("date_to") and d > row["date_to"]:
        return False
    if row.get("nth") and nth != row["nth"]:
        return False
    return True


def row_of(rows, rec, nth):
    return next((k for k, row in enumerate(rows) if fits(row, rec, nth)), None)


def table(eid):
    """The rows, and for every photo which row it takes (what the page shows before and after apply)."""
    e = store.load_exp(eid)
    rows = get_rows(e)
    recs = frames.list_frames(eid)
    nth = nth_of(recs)
    per_row = [dict(row, index=k, frames=[], n_ignoring_nth=0) for k, row in enumerate(rows)]
    unmatched, photos = 0, []
    for r in sorted(recs, key=lambda r: (r["meta"].get("date") or "", r["meta"].get("light") or "", folders.folder_of(r), r["meta"].get("time") or "")):
        k = row_of(rows, r, nth[r["id"]])
        for j, row in enumerate(rows):            # why a row matches nothing: its "nth" asks for a photo that is not there
            if row.get("nth") and fits(dict(row, nth=None), r, nth[r["id"]]):
                per_row[j]["n_ignoring_nth"] += 1
        found = [p["plant"] for p in (r.get("result") or {}).get("plants", []) if p["area"]]
        have = frames.plant_numbers(r)
        item = dict(id=r["id"], filename=r["filename"], folder=folders.folder_of(r), date=r["meta"].get("date"), light=r["meta"].get("light"),
                    nth=nth[r["id"]], n_found=len(found), row=k, numbers=have, applied=k is not None and have == rows[k]["numbers"],
                    by_hand=bool(have) and r["meta"].get("plant_map") is None, numbers_ok=frames.summary(r)["numbers_ok"],
                    cut=bool(r.get("cut")), stale=bool(r.get("cut")) and r["cut"]["rev"] != r["rev"])
        photos.append(item)
        if k is None:
            unmatched += 1
        else:
            per_row[k]["frames"].append(item["id"])
    return dict(rows=per_row, photos=photos, n_frames=len(recs), n_unmatched=unmatched,
                n_to_apply=sum(1 for p in photos if p["row"] is not None and not p["applied"] and not p["by_hand"]),
                n_mismatch=sum(1 for p in photos if p["numbers_ok"] is False),
                order=frames.get_layout(e)["order"], order_text=seg_frame.ORDERS[frames.get_layout(e)["order"]])


def set_rows(eid, rows):
    if len(rows or []) > MAX_ROWS:
        raise ValueError(f"最多 {MAX_ROWS} 列")
    clean = [clean_row(r, k) for k, r in enumerate(rows or [], 1)]
    with store.lock(eid):
        e = store.load_exp(eid)
        if clean:
            e["plant_maps"] = clean
        else:
            e.pop("plant_maps", None)
        store.save_exp(e)
    return table(eid)


def apply(eid, overwrite_hand=False):
    """Give every photo the numbers of the row it fits. Photos whose list a person typed on the photo itself keep it
    (overwrite_hand=True: the table wins). A photo that got its list from the table and now fits no row goes back to
    its start number, and the treatments it belongs to are numbered one after the other again (folders.renumber).
    Returns dict(changed=n, back_to_start=n, table=...)."""
    with store.lock(eid):
        rows = get_rows(store.load_exp(eid))
        recs = frames.list_frames(eid)
        nth = nth_of(recs)
        changed = back = 0
        for r in recs:
            if r.get("error") and not r.get("result"):
                continue
            k = row_of(rows, r, nth[r["id"]])
            have = frames.plant_numbers(r)
            hand = bool(have) and r["meta"].get("plant_map") is None
            if k is not None:
                if hand and not overwrite_hand:
                    continue
                if have != rows[k]["numbers"] or r["meta"].get("plant_map") != k:
                    frames.update(eid, r["id"], meta=dict(plant_numbers=rows[k]["numbers"], plant_map=k))
                    changed += 1
            elif have and not hand:               # its row was removed or changed: back to the start number
                frames.update(eid, r["id"], meta=dict(plant_numbers=None, plant_map=None))
                back += 1
        if back:
            folders.renumber(eid)
        return dict(changed=changed, back_to_start=back, table=table(eid))

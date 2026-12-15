"""Plant numbers from a table (fork v0.16.0.1, backend/plantmap.py): photos whose plants were sorted into new groups
part way through an experiment still follow the same plant."""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("CANOPY_DATA", tempfile.mkdtemp(prefix="canopy_test_"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from test_folders import client, upload, frame  # noqa: E402
import frames  # noqa: E402

PRE = ("2026-12-04", "10-00-00")
POST = ("2026-12-07", "10-00-00")
# 2 rows x 3 plants; numbered row by row, left to right
SPOTS = [(150, 150), (450, 150), (750, 150), (150, 450), (450, 450), (750, 450)]


def experiment(name):
    e = client.post("/api/exps", json={"name": name}).json()
    client.post(f"/api/exps/{e['id']}/frames/layout", json={"n_plants": 6, "order": "row_lr_tb", "apply": "none"})
    paths = [f"T2/{g}/{d}_{t[:2]}-{k}0-00__Color.png" for d, t in (PRE, POST) for k, g in enumerate(("CK", "BC"))]
    ids = upload(e["id"], paths)
    client.post(f"/api/exps/{e['id']}/frames/meta", json={"ids": list(ids.values()), "light": "T2", "numbering": "continue"})
    return e["id"], ids, paths


def numbers_at_spots(eid, fid):
    f = frame(eid, fid)
    out = []
    for x, y in SPOTS:
        s = min(f["seeds"], key=lambda s: (s["x"] - x) ** 2 + (s["y"] - y) ** 2)
        out.append(s["plant"])
    return out


ROWS = [
    dict(light="T2", folder="CK", date_to="2026-12-06", numbers="1,2,3,4,5,6", note="接種前"),
    dict(light="T2", folder="BC", date_to="2026-12-06", numbers="7 8 9 10 11 12"),
    dict(light="T2", folder="CK", date_from="2026-12-07", numbers=[3, 4, 5, 6, 7, 12], note="接種後"),
    dict(light="T2", folder="BC", date_from="2026-12-07", numbers=[1, 2, 8, 9, 10, 11]),
]


def test_without_a_table_nothing_changes():
    eid, ids, paths = experiment("no map")
    t = client.get(f"/api/exps/{eid}/frames/plantmap").json()
    assert t["rows"] == [] and t["n_unmatched"] == 4 and t["n_to_apply"] == 0
    assert "plant_maps" not in client.get(f"/api/exps/{eid}").json()["exp"]
    # the usual numbering: same batch + date + treatment one after the other in capture order
    assert numbers_at_spots(eid, ids[paths[2]]) == [1, 2, 3, 4, 5, 6]
    assert numbers_at_spots(eid, ids[paths[3]]) == [7, 8, 9, 10, 11, 12]
    assert all(frame(eid, i)["summary"]["numbers_ok"] is None for i in ids.values())
    r = client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={}).json()
    assert r["changed"] == 0 and r["back_to_start"] == 0


def test_table_numbers_follow_the_plant_across_the_regrouping():
    eid, ids, paths = experiment("map")
    t = client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": ROWS}).json()
    assert [r["numbers"] for r in t["rows"]][:2] == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]]
    assert t["n_unmatched"] == 0 and t["n_to_apply"] == 4
    r = client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={}).json()
    assert r["changed"] == 4
    assert numbers_at_spots(eid, ids[paths[0]]) == [1, 2, 3, 4, 5, 6]
    assert numbers_at_spots(eid, ids[paths[1]]) == [7, 8, 9, 10, 11, 12]
    assert numbers_at_spots(eid, ids[paths[2]]) == [3, 4, 5, 6, 7, 12]
    assert numbers_at_spots(eid, ids[paths[3]]) == [1, 2, 8, 9, 10, 11]
    assert all(frame(eid, i)["summary"]["numbers_ok"] is True for i in ids.values())
    # renumbering the treatments (folders.py) leaves photos with a list alone
    client.post(f"/api/exps/{eid}/frames/renumber")
    assert numbers_at_spots(eid, ids[paths[2]]) == [3, 4, 5, 6, 7, 12]
    # the cut-outs carry the plant numbers: plant 7 is in the BC tray before and in the CK tray after
    for fid in ids.values():
        assert client.post(f"/api/exps/{eid}/frames/{fid}/cut").status_code == 200
    imgs = client.get(f"/api/exps/{eid}").json()["images"]
    seven = sorted((i["meta"]["date"], i["meta"]["frame_file"].split("/")[1]) for i in imgs if i["meta"]["plant"] == 7)
    assert seven == [("2026-12-04", "BC"), ("2026-12-07", "CK")]
    assert sorted(i["meta"]["plant"] for i in imgs if i["meta"]["date"] == "2026-12-07") == list(range(1, 13))


def test_rows_changed_or_removed_and_bad_rows():
    eid, ids, paths = experiment("map change")
    client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": ROWS})
    client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={})
    # a list typed on one photo by hand is kept when the table is applied again
    assert client.patch(f"/api/exps/{eid}/frames/{ids[paths[2]]}", json={"meta": {"plant_numbers": "12 7 6 5 4 3"}}).status_code == 200
    assert numbers_at_spots(eid, ids[paths[2]]) == [12, 7, 6, 5, 4, 3]
    client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={})
    assert numbers_at_spots(eid, ids[paths[2]]) == [12, 7, 6, 5, 4, 3]
    client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={"overwrite_hand": True})
    assert numbers_at_spots(eid, ids[paths[2]]) == [3, 4, 5, 6, 7, 12]
    # rows taken away: those photos go back to start numbers, numbered one after the other again
    client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": ROWS[:2]})
    r = client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={}).json()
    assert r["back_to_start"] == 2
    assert sorted(numbers_at_spots(eid, ids[paths[2]]) + numbers_at_spots(eid, ids[paths[3]])) == list(range(1, 13))
    assert frame(eid, ids[paths[2]])["meta"].get("plant_numbers") is None
    # a list shorter than the plants on the photo: the rest get numbers after the list, and the photo is reported
    client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": [dict(folder="CK", date_from="2026-12-07", numbers="3, 4, 5")]})
    client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={})
    assert numbers_at_spots(eid, ids[paths[2]]) == [3, 4, 5, 6, 7, 8]
    t = client.get(f"/api/exps/{eid}/frames/plantmap").json()
    assert t["n_mismatch"] == 1 and frame(eid, ids[paths[2]])["summary"]["numbers_ok"] is False
    for bad, msg in ((dict(numbers=""), "沒有株號清單"), (dict(numbers="1, 1"), "重複"), (dict(numbers="0"), "1–250"),
                     (dict(numbers="1", date_from="12/07"), "看不懂"), (dict(numbers="1", date_from="2026-12-08", date_to="2026-12-07"), "之後"),
                     (dict(numbers="a b"), "只能有數字")):
        r = client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": [bad]})
        assert r.status_code == 400 and msg in r.json()["detail"], (bad, r.json())


def test_nth_photo_of_a_folder():
    """Two photos of 3 plants each in one folder on one day (the T3 trays of 12/12 and 12/13)."""
    assert frames.clean_numbers("3、4，5") == [3, 4, 5] and frames.clean_numbers([]) is None
    eid, ids, paths = experiment("nth")
    rows = [dict(folder="CK", date_from="2026-12-07", nth=1, numbers="1 3 5 8 10 12")]
    t = client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": rows}).json()
    assert len(t["rows"][0]["frames"]) == 1
    rows[0]["nth"] = 2
    t = client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": rows}).json()
    assert t["rows"][0]["frames"] == []
    assert t["rows"][0]["n_ignoring_nth"] == 1          # says why: only one photo there, so "2nd photo" matches nothing
    rows[0].pop("nth")
    t = client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": rows}).json()
    assert len(t["rows"][0]["frames"]) == 1 and t["rows"][0]["n_ignoring_nth"] == 0

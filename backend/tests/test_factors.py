"""Plant factor table, grouping by a factor, dpi and the change from a baseline (fork v0.16.0.1:
backend/plantfactors.py, growth.baseline_delta, export.delta_table)."""
import io
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
os.environ.setdefault("CANOPY_DATA", tempfile.mkdtemp(prefix="canopy_test_"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from test_folders import client  # noqa: E402
from test_plantmap import experiment, ROWS  # noqa: E402
import growth  # noqa: E402
import plantfactors  # noqa: E402

CK = [3, 4, 5, 6, 7, 12]
TABLE = "處理\t株號\t接種\t接種方式\t濃度\n" + "\n".join(
    f"T2\t2-{k}\t{'CK' if k in CK else 'BC'}\t{'' if k in CK else ('M1' if k in (1, 2, 8) else 'M2')}\t{0 if k in CK else 100000}" for k in range(1, 13))


def cut_experiment(name, with_map=True):
    eid, ids, paths = experiment(name)
    if with_map:
        client.put(f"/api/exps/{eid}/frames/plantmap", json={"rows": ROWS})
        client.post(f"/api/exps/{eid}/frames/plantmap/apply", json={})
    for fid in ids.values():
        assert client.post(f"/api/exps/{eid}/frames/{fid}/cut").status_code == 200
    client.post(f"/api/exps/{eid}/autolabel", json={"apply": True})
    return eid


def xlsx(eid):
    r = client.get(f"/api/exps/{eid}/export.xlsx")
    assert r.status_code == 200
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None)


def test_without_a_factor_table_nothing_changes():
    eid = cut_experiment("no factors", with_map=False)
    o = client.get(f"/api/exps/{eid}/factors").json()
    assert o["table"] is None and o["group"] is None and o["n_plants"] == 12
    g = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    assert g["lights"] == ["T2"] and g["delta"] is None
    x = xlsx(eid)
    assert not [c for c in x["per_plant"].columns if c.startswith("fac_") or c == "group"]
    assert "per_plant_delta" not in x and not any(str(i).startswith(("factor", "plant_map", "baseline")) for i in x["parameters"]["item"])
    assert set(client.get(f"/api/exps/{eid}").json()["conditions"]) == {"1204 T2", "1207 T2"}


def test_factor_table_grouping_dpi_and_baseline():
    eid = cut_experiment("factors")
    o = client.put(f"/api/exps/{eid}/factors", json={"text": TABLE, "notes": {"接種方式": {"M1": "孢子懸浮液 + Tween 20", "M2": "孢子懸浮液 + Tween 20 + SMB"}},
                                                      "units": {"濃度": "spores/mL"}}).json()
    cols = {c["key"]: c for c in o["table"]["columns"]}
    assert cols["接種"]["kind"] == "category" and cols["接種"]["levels"] == ["BC", "CK"]
    assert cols["濃度"]["kind"] == "number" and cols["濃度"]["unit"] == "spores/mL"
    assert cols["接種方式"]["notes"]["M2"].endswith("SMB") and o["n_plants_found"] == 12 and o["rows_missing"] == []
    # grouping by a factor: treatment·level everywhere; the plant keeps its level before inoculation too
    assert client.put(f"/api/exps/{eid}/factors/group", json={"key": "濃度"}).status_code == 400     # numbers are not groups
    o = client.put(f"/api/exps/{eid}/factors/group", json={"key": "接種"}).json()
    assert o["group"] == "接種"
    assert set(client.get(f"/api/exps/{eid}").json()["conditions"]) == {"1204 T2·BC", "1204 T2·CK", "1207 T2·BC", "1207 T2·CK"}
    g = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    assert g["lights"] == ["T2·BC", "T2·CK"]
    seven = next(p for p in g["plants"] if p["plant"] == 7)
    assert seven["light"] == "T2·CK" and set(seven["values"]) == {"2026-12-04", "2026-12-07"}    # followed across the regrouping
    # dpi: the day-0 kind "inoculation"
    client.put(f"/api/exps/{eid}/day0", json={"kind": "inoculation", "dates": {"": "2026-12-06"}})
    g = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    assert g["day0_kind"] == "inoculation" and g["days"] == {"2026-12-04": -2, "2026-12-07": 1}
    # the change from each plant's own baseline
    assert client.patch(f"/api/exps/{eid}", json={"baseline_dates": ["12/04"]}).status_code == 400
    client.patch(f"/api/exps/{eid}", json={"baseline_dates": ["2026-12-04"], "control_light": "T2·CK"})
    g = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    d = g["delta"]
    assert d["baseline"] == ["2026-12-04"] and d["n_without_baseline"] == 0
    assert [s["light"] for s in d["series"]] == ["T2·BC", "T2·CK"]
    assert all(abs(pt["mean"]) < 1e-9 for s in d["series"] for pt in s["points"] if pt["date"] == "2026-12-04")
    assert [t["date"] for t in d["tests"]] == ["2026-12-07"] and d["tests"][0]["n_groups"] == 2 and "p_fdr" in d["tests"][0]
    assert client.get(f"/api/exps/{eid}/growth?trait=area&baseline=").json()["delta"] is None
    # Excel
    x = xlsx(eid)
    pp = x["per_plant"]
    assert {"fac_接種", "fac_接種方式", "fac_濃度", "group"} <= set(pp.columns)
    assert set(pp.loc[pp["plant_no"] == 7, "group"]) == {"T2·CK"} and set(pp.loc[pp["plant_no"] == 7, "fac_接種"]) == {"CK"}
    assert set(x["per_treatment_date"]["light"]) == {"T2·BC", "T2·CK"}
    dl = x["per_plant_delta"]
    assert len(dl) and set(dl["light"]) == {"T2·BC", "T2·CK"} and (dl.loc[dl["date"] == "2026-12-04", "delta"].abs() < 1e-9).all()
    items = set(x["parameters"]["item"])
    assert {"factor:接種", "factor_group", "baseline_dates", "plant_map:1"} <= items
    assert {"fac_… / group", "per_plant_delta", "day = dpi", "plant_map"} <= set(x["README"]["item"])
    assert "fac_接種" in set(x["how_measured"]["column"])
    # removing the grouping and the table: back to treatments only
    client.put(f"/api/exps/{eid}/factors/group", json={"key": None})
    assert client.get(f"/api/exps/{eid}/growth?trait=area").json()["lights"] == ["T2"]
    assert set(client.get(f"/api/exps/{eid}").json()["conditions"]) == {"1204 T2", "1207 T2"}
    client.put(f"/api/exps/{eid}/factors/group", json={"key": "接種"})
    client.delete(f"/api/exps/{eid}/factors")
    assert "factor_group" not in client.get(f"/api/exps/{eid}").json()["exp"]


def test_bad_tables():
    eid = cut_experiment("bad factors", with_map=False)
    for text, msg in (("", "空的"), ("處理\t接種\nT2\tCK", "株號"), ("株號\t接種\n1\tCK", "處理"), ("處理\t株號\nT2\t1", "分組欄位"),
                      ("處理\t株號\t接種\nT2\t1\tCK\nT2\t01\tBC", "重複"), ("處理\t株號\t接種\nT2\t\tCK", "沒有株號")):
        r = client.put(f"/api/exps/{eid}/factors", json={"text": text})
        assert r.status_code == 400 and msg in r.json()["detail"], (text, r.json())
    r = client.put(f"/api/exps/{eid}/factors", json={"text": "處理,株號,接種\nT2,1,CK", "kinds": {"接種": "number"}})
    assert r.status_code == 400 and "不是數字" in r.json()["detail"]
    # rows that name no plant of the experiment are listed; CSV and a table without a treatment column work
    o = client.put(f"/api/exps/{eid}/factors", json={"text": "株號,接種\n1,CK\n99,BC", "fixed_light": "T2"}).json()
    assert o["rows_missing"] == [dict(light="T2", plant=99, batch=None)] and o["n_plants_found"] == 1


def test_bh_and_labels():
    assert growth.bh([0.01, 0.04, None, 0.03]) == [0.03, 0.04, None, 0.04]
    e = dict(plant_factors=plantfactors.build("處理\t株號\t接種\nT2\t7\tCK"), factor_group="接種")
    f = plantfactors.group_label(e)
    assert f(dict(light="t-2", plant=7)) == "t-2·CK" and f(dict(light="T2", plant=8)) is None and f(dict(plant=7)) is None

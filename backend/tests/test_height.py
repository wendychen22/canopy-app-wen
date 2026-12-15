"""Height-corrected sizes (fork v0.16.0.1, backend/heightcorr.py)."""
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
from test_factors import cut_experiment  # noqa: E402
import heightcorr  # noqa: E402

HEIGHTS = "日期\t處理\t株號\t株高\n2026-12-04\tT2\t\t10\n2026-12-10\tT2\t\t16\n2026-12-07\tT2\t2-7\t20"


def per_plant(eid):
    return pd.read_excel(io.BytesIO(client.get(f"/api/exps/{eid}/export.xlsx").content), sheet_name=None)


def test_off_by_default_and_needs_scale_and_distance():
    eid = cut_experiment("height off", with_map=False)
    o = client.get(f"/api/exps/{eid}/height").json()
    assert o["settings"] is None and not o["ready"]
    client.patch(f"/api/exps/{eid}", json={"px_per_cm": 34.3})
    x = per_plant(eid)
    assert not [c for c in x["per_plant"].columns if "_hc" in c or c.startswith("hc_")]
    assert not any(str(i).startswith("height_correction") for i in x["parameters"]["item"])
    r = client.put(f"/api/exps/{eid}/height", json={"on": True})
    assert r.status_code == 400 and "相機" in r.json()["detail"]
    for bad, msg in (({"camera_cm": 70, "fraction": 1.5}, "0–1"), ({"camera_cm": 70, "ruler_cm": 80}, "低於相機"),
                     ({"camera_cm": 70, "text": "日期\t處理\t株高\n12/04\tT2\t10"}, "看不懂"), ({"camera_cm": 70, "text": "處理\t株高\nT2\t10"}, "標題"),
                     ({"camera_cm": 70, "text": "日期\t處理\t株高\n2026-12-04\tT2\tabc"}, "不是數字")):
        r = client.put(f"/api/exps/{eid}/height", json=bad)
        assert r.status_code == 400 and msg in r.json()["detail"], (bad, r.json())


def test_corrected_columns_follow_the_formula():
    eid = cut_experiment("height on")
    client.patch(f"/api/exps/{eid}", json={"px_per_cm": 34.3})
    o = client.put(f"/api/exps/{eid}/height", json={"on": True, "camera_cm": 70, "ruler_cm": 0, "fraction": 1, "text": HEIGHTS}).json()
    assert o["ready"] and o["n_plants"] == 24 and o["n_with_height"] == 24
    assert o["example"][1] == dict(height_cm=10, area_factor=round((60 / 70) ** 2, 3))
    pp = per_plant(eid)["per_plant"]
    # 12/04: every T2 plant 10 cm; 12/07: plant 7 measured 20 cm, the others interpolated 10 -> 16 cm over 6 days = 13 cm
    for _, r in pp.iterrows():
        h = 10 if r["date"] == "2026-12-04" else 20 if r["plant_no"] == 7 else 13
        k = (70 - h) / 70
        assert abs(r["hc_plant_height"] - h) < 1e-6
        assert abs(r["area_hc_cm2"] - r["area_cm2"] * k * k) < 1e-3 and abs(r["perimeter_hc_cm"] - r["perimeter_cm"] * k) < 1e-3
    x = per_plant(eid)
    assert "*_hc_cm / *_hc_cm2" in set(x["how_measured"]["column"]) and "height_correction:camera_cm" in set(x["parameters"]["item"])
    assert set(x["omnibus_tests"]["trait"]) >= {"area_hc_cm2", "area_cm2"}
    assert "hc_plant_height" not in set(x["omnibus_tests"]["trait"])        # the inputs are not tested as if they were traits
    g = client.get(f"/api/exps/{eid}/growth?trait=area_hc_cm2").json()
    assert g["n_rows"] == 24
    assert client.get("/api/meta").json()["labels"]["area_hc"].endswith("（株高修正）")
    # half the height, the ruler 2 cm above the cloth, no interpolation: plants on 12/07 without their own row have no value
    client.put(f"/api/exps/{eid}/height", json={"fraction": 0.5, "ruler_cm": 2, "interpolate": False})
    pp = per_plant(eid)["per_plant"]
    d7 = pp[pp["date"] == "2026-12-07"]
    assert d7.loc[d7["plant_no"] != 7, "area_hc_cm2"].isna().all()
    r7 = d7[d7["plant_no"] == 7].iloc[0]
    assert abs(r7["area_hc_cm2"] - r7["area_cm2"] * ((70 - 10) / 68) ** 2) < 1e-3
    # turning it off: the columns are gone, the settings stay for later; deleting forgets them
    client.put(f"/api/exps/{eid}/height", json={"on": False})
    assert "area_hc_cm2" not in per_plant(eid)["per_plant"].columns
    assert client.get(f"/api/exps/{eid}/height").json()["settings"]["camera_cm"] == 70
    client.delete(f"/api/exps/{eid}/height")
    assert client.get(f"/api/exps/{eid}/height").json()["settings"] is None


def test_height_lookup():
    s = dict(heightcorr.DEFAULT, rows=heightcorr.parse_rows(HEIGHTS))
    f = heightcorr.height_of(s)
    assert f(dict(light="t-2", plant=3, date="2026-12-04")) == (10, "treatment")
    assert f(dict(light="T2", plant=7, date="2026-12-07")) == (20, "plant")
    assert f(dict(light="T2", plant=3, date="2026-12-01"))[0] is None          # never beyond the measured dates
    assert f(dict(light="T3", plant=3, date="2026-12-04"))[0] is None

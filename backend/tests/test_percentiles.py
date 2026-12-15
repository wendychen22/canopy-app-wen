"""10th and 90th percentiles of the plant's pixels (fork v0.16.0.1, spectral.measure / indices.compute): a small spot
barely moves the mean but shows in the tail."""
import io
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
os.environ.setdefault("CANOPY_DATA", tempfile.mkdtemp(prefix="canopy_test_"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from test_spectral import client, bands, post, colour_png  # noqa: E402
import indices  # noqa: E402
import spectral  # noqa: E402
import store  # noqa: E402

LEAF = {405: .06, 430: .05, 450: .05, 475: .06, 500: .11, 540: .16, 600: .15, 630: .12, 680: .08, 700: .16,
        730: .25, 770: .28, 800: .30, 850: .31, 900: .32, 980: .33}


def crop(spot_frac=0.0):
    """A 100 x 100 plant; the first `spot_frac` of its pixels (by row) have twice the red reflectance at 680 nm."""
    nm = np.array(spectral.KNOWN, np.int16)
    data = np.zeros((102, 102, len(nm)), np.uint16)
    mask = np.zeros((102, 102), np.uint8)
    mask[1:101, 1:101] = 255
    for j, w in enumerate(spectral.KNOWN):
        data[1:101, 1:101, j] = round(LEAF[w] * spectral.UNIT)
    n = int(round(spot_frac * 100))
    if n:
        data[1:1 + n, 1:101, spectral.KNOWN.index(680)] = round(2 * LEAF[680] * spectral.UNIT)
    return dict(nm=nm, data=data, mask=mask, sbit=np.full(len(nm), 12, np.uint8), sat=np.zeros(len(nm), np.int32), bbox=np.array([0, 0, 102, 102], np.int32))


def test_a_small_spot_shows_in_the_tail_not_in_the_mean():
    clean, spot = spectral.measure(crop()), spectral.measure(crop(0.05))
    k = "refl_680"
    assert len(clean["spread"][k]) == 4 and len(clean["spread"]["ndvi"]) == 4
    med, sd, p10, p90 = clean["spread"][k]
    assert abs(p10 - 8.0) < 0.01 and abs(p90 - 8.0) < 0.01 and sd < 1e-6
    # a spot on 4 % of the (inner) pixels: the mean rises by ~4 %; below 10 % of the pixels p90 does not see it at all
    assert 1.03 < spot["values"][k] / clean["values"][k] < 1.06
    assert abs(spot["spread"][k][3] - 8.0) < 0.01
    # a spot on ~14 %: the mean rises ~14 %, p90 doubles (it now lies inside the spot), NDVI p10 falls, NDVI p90 stays
    big = spectral.measure(crop(0.15))
    assert 1.10 < big["values"][k] / clean["values"][k] < 1.18
    assert abs(big["spread"][k][3] - 16.0) < 0.01 and abs(big["spread"][k][2] - 8.0) < 0.01
    assert big["spread"]["ndvi"][2] < clean["spread"]["ndvi"][2] - 0.1
    assert abs(big["spread"]["ndvi"][3] - clean["spread"]["ndvi"][3]) < 1e-6
    assert "p10" not in indices.signature([680, 800]) and indices.signature([680, 800]) != ""


def test_export_and_plants_measured_before():
    eid = client.post("/api/exps", json={"name": "percentiles"}).json()["id"]
    cap = "2026-06-10_09-58-27"
    bands(eid, cap)
    fr = post(eid, f"{cap}__Color.png", colour_png())
    client.post(f"/api/exps/{eid}/frames/{fr['id']}/cut")
    client.post(f"/api/exps/{eid}/batch", json={"ids": [r["id"] for r in store.list_imgs(eid)], "action": "assign", "condition": "A"})
    assert client.get(f"/api/exps/{eid}").json()["spectral_stale"] == 0
    # a plant measured by v0.16.0: [median, SD] only, and the old signature -> counted as out of date, export still works
    rec = store.list_imgs(eid)[0]
    rec["spectral"]["spread"] = {k: v[:2] for k, v in rec["spectral"]["spread"].items()}
    rec["spectral"]["index_sig"] = "old"
    store.save_img(eid, rec)
    assert client.get(f"/api/exps/{eid}").json()["spectral_stale"] == 1
    x = pd.read_excel(io.BytesIO(client.get(f"/api/exps/{eid}/export.xlsx").content), sheet_name=None)
    w = x["spectral_within_plant"]
    assert {"p10", "p90"} <= set(w.columns)
    assert w.loc[w["image_id"] == rec["id"], "p10"].isna().all() and w.loc[w["image_id"] != rec["id"], "p90"].notna().all()
    assert any("p10" in str(t) for t in x["README"]["text"])
    # recomputing from the stored band cut-outs fills them in
    assert client.post(f"/api/exps/{eid}/spectral/recompute").json()["plants"] == 1
    assert all(len(v) == 4 for v in store.load_img(eid, rec["id"])["spectral"]["spread"].values())
    assert client.get(f"/api/exps/{eid}").json()["spectral_stale"] == 0

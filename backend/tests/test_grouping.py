"""Grouping the compare step by the condition instead of the treatment (fork v0.16.0.2: growth._grouper).

The treatment comes from the folder, so when the folders are named differently from one day to the next the same
plant lands in two treatments and no change can be paired. The condition is set by hand in step 2, so numbering by
plant follows one plant through every date. The default stays the treatment: nothing already measured moves.
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("CANOPY_DATA", tempfile.mkdtemp(prefix="canopy_test_"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from test_folders import client  # noqa: E402
from test_factors import cut_experiment  # noqa: E402
from test_plantmap import experiment  # noqa: E402
import growth  # noqa: E402
import store  # noqa: E402
import frames  # noqa: E402

LATE = "2026-12-07"


def experiment_whose_treatment_is_renamed(name, to="T9"):
    """What the lab hit: the later date's folder is named differently, so its photos get another treatment.
    The treatment is set before the plants are cut, as it would be when the photos are first sorted."""
    eid, ids, paths = experiment(name)
    late = [fid for r in frames.list_frames(eid) if (r.get("meta") or {}).get("date") == LATE for fid in [r["id"]]]
    assert len(late) == 2
    client.post(f"/api/exps/{eid}/frames/meta", json={"ids": late, "light": to, "numbering": "continue"})
    for fid in ids.values():
        assert client.post(f"/api/exps/{eid}/frames/{fid}/cut").status_code == 200
    client.post(f"/api/exps/{eid}/autolabel", json={"apply": True})
    return eid


def one_condition_per_plant(eid):
    for r in store.list_imgs(eid):
        n = (store.image_meta(r) or {}).get("plant")
        client.post(f"/api/exps/{eid}/batch", json={"ids": [r["id"]], "action": "assign", "condition": f"株{n}"})


def test_the_default_is_the_treatment_and_an_unknown_name_falls_back():
    eid = cut_experiment("group default", with_map=False)
    plain = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    same = client.get(f"/api/exps/{eid}/growth?trait=area&group=light").json()
    odd = client.get(f"/api/exps/{eid}/growth?trait=area&group=wat").json()
    assert plain["group"] == "light" and plain["lights"] == ["T2"]
    assert same == plain and odd == plain                      # the option off changes nothing at all
    assert client.get(f"/api/exps/{eid}/spectrum?group=condition").json()["group"] == "condition"
    assert "light" in growth.GROUPS and "condition" in growth.GROUPS


def test_a_treatment_that_changes_name_breaks_pairing_and_the_condition_mends_it():
    eid = experiment_whose_treatment_is_renamed("group by condition")
    by_treat = client.get(f"/api/exps/{eid}/growth?trait=area").json()
    assert by_treat["lights"] == ["T2", "T9"]                  # one plant, two treatments
    assert by_treat["change"] is None or all(r["n_pairs"] == 0 for r in by_treat["change"]["rows"])

    one_condition_per_plant(eid)
    by_cond = client.get(f"/api/exps/{eid}/growth?trait=area&group=condition").json()
    assert by_cond["group"] == "condition"
    assert by_cond["lights"] == [f"株{n}" for n in range(1, 13)]
    assert by_cond["n_plants"] == 12
    rows = by_cond["change"]["rows"]
    assert len(rows) == 12 and all(r["n_pairs"] == 1 for r in rows)   # every plant followed across both dates
    assert all(r["mean_d0"] is not None and r["mean_d1"] is not None for r in rows)


def test_a_photo_with_no_condition_is_counted_as_skipped():
    eid = cut_experiment("group no condition", with_map=False)
    ids = [r["id"] for r in store.list_imgs(eid)]
    client.post(f"/api/exps/{eid}/batch", json={"ids": ids, "action": "assign", "condition": ""})
    g = client.get(f"/api/exps/{eid}/growth?trait=area&group=condition").json()
    assert g["lights"] == [] and g["skipped"].get("no condition") == len(ids)
    assert client.get(f"/api/exps/{eid}/growth?trait=area").json()["lights"] == ["T2"]   # by treatment it still works

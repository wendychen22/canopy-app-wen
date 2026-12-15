"""The modified edition (fork canopy-app-wen): it says so, and its one-click update looks at the fork, never at
mpfilab/canopy-app (an update from there would replace the fork's changes with the PI's release)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import export  # noqa: E402
import update  # noqa: E402


def test_version_is_a_number_the_updater_reads():
    assert update.vtuple(export.APP_VERSION) > update.vtuple("0.16.0")       # newer than the release it came from


def test_updates_come_from_the_fork():
    assert update.REPO == "wendychen22/canopy-app-wen"
    assert "mpfilab" not in update.VERSION_URL and "mpfilab" not in update.ZIP_URL


def test_edition_is_written_with_the_versions():
    v = export.versions()
    assert v["app"] == export.APP_VERSION and "canopy-app-wen" in v["edition"]

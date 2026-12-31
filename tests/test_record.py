"""The record counts an entry only when somebody else agreed, or a test reruns."""
import copy, json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import record  # noqa: E402

KEPT = json.loads((ROOT / "record/entries.json").read_text())
MERGED = {"state": "merged", "title": "fix(hooks): fail closed", "opened": "2026-12-13", "closed": "2026-12-13",
          "url": "https://github.com/a/b/pull/1"}


def test_totals_and_title():
    built = record.build({"a/b#1": MERGED}, KEPT)
    assert built["totals"]["merged"] == 1
    assert built["totals"]["accepted"] == 1 + sum(built["totals"][k] for k in ("findings", "fixed", "replays"))
    assert built["entries"][0]["what"] == "Fail closed"


@pytest.mark.parametrize("key,change", [
    ("Yonkoo11/quorum#1", {"url": "https://github.com/Yonkoo11/quorum/pull/1"}),
    ("a/b#1", {"url": "https://github.com/c/d/pull/9"}),
    ("a/b#1", {"state": "approved"}),
    ("a/b#1", {"closed": "0001-01-01"}),
])
def test_false_pull_is_refused(key, change):
    with pytest.raises(ValueError):
        record.build({key: {**MERGED, **change}}, KEPT)


@pytest.mark.parametrize("group,url", [
    ("findings", "https://github.com/Yonkoo11/audit-portfolio"),
    ("findings", "https://example.com/code4rena.com"),
    ("findings", "https://code4rena.com.example.com/x"),
    ("findings", ""),
    ("fixed", "https://github.com/Yonkoo11/quorum/issues/1"),
    ("fixed", "https://github.com/a/b/pull/1"),
    ("replays", record.PROOFS + "NeverRan.t.sol"),
    ("replays", record.PROOFS),
])
def test_false_kept_entry_is_refused(group, url):
    kept = copy.deepcopy(KEPT)
    kept[group].append({"what": "planted", "where": "planted", "date": "2026-12", "url": url})
    with pytest.raises(ValueError):
        record.build({}, kept)


def test_text_from_outside_is_escaped():
    built = record.build({"a/b#1": {**MERGED, "title": "fix: <img src=x onerror=alert(1)>"}}, KEPT)
    assert "<img" not in record.row(built["entries"][0])

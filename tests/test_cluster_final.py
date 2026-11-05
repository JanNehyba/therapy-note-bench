"""The figures behind the grouping that is in the sheet, and the awkward one.

`czech.groupings.pragmatic_clusters` carries no number, on purpose: the numbers
live in `clustering/final.json`, which recomputes them from the runs. These
tests hold the two that bound what may be said about the groups -- that none of
them clears the stability threshold, and that the nine-group cut this one was
derived from clears it three times, so the repair cost stability.
"""

from __future__ import annotations

import json

import pytest

from tnb.config import REPO_ROOT

GEN2 = REPO_ROOT / "research" / "gen2"
FINAL = GEN2 / "clustering" / "final.json"
CZECH = GEN2 / "catalog" / "czech.json"


@pytest.fixture(scope="module")
def final():
    return json.loads(FINAL.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def czech():
    return json.loads(CZECH.read_text(encoding="utf-8"))


def test_the_figures_describe_the_grouping_that_shipped(final, czech):
    """A figure about a grouping nobody uses is worse than no figure."""
    record = czech["groupings_pragmatic"]
    shipped = czech["groupings"][record["grouping"]]
    rows = {row["group"]: row for row in final["shipped"]["groups"]}
    assert set(rows) == set(shipped)
    for name, members in shipped.items():
        assert rows[name]["criteria"] == sorted(members), name
        assert rows[name]["size"] == len(members)
    assert final["shipped"]["outside_any_group"] == sorted(record["outside"])


def test_no_group_in_the_sheet_clears_the_stability_threshold(final):
    """Which is why the column is an ordering and not a structure.

    Hennig's method resamples and compares each group with the nearest group of
    the resample; `fpc::clusterboot` calls 0.75 and above stable, 0.60 to 0.75 a
    pattern whose membership is doubtful, and below 0.60 not to be trusted. The
    resampling unit here is the runs, because the question that matters is
    whether the grouping depends on which models were asked.

    If this ever stops being true the sentences built on it have to be rewritten,
    in `clustering/final.json`, in `czech.groupings_pragmatic` and in the Czech
    document for the co-authors.
    """
    assert final["bootstrap"]["unit"] == "the runs"
    assert final["thresholds"]["stable"] == 0.75
    assert final["shipped"]["above_the_stable_threshold"] == 0
    assert all(row["verdict"] != "stable" for row in final["shipped"]["groups"])
    assert (
        sum(1 for row in final["shipped"]["groups"] if row["verdict"] == "not to be trusted") == 3
    )
    assert "Stability is not validity" in final["thresholds"]["caveat"]
    assert "ordering for reading" in final["what_follows_from_it"]


def test_the_repair_cost_stability_and_the_artefact_says_so(final):
    """The nine-group cut is more stable and asserts what the catalog denies.

    Both are published side by side because the comparison is the finding: the
    strongest co-clustering signal in the pool was a nesting the catalog had
    already named. K01, K37 and K38 travelled together in every run because a
    wrong number is also an unsupported claim, and separating them -- which both
    definitions ask for in the words `Distinct from K01` -- leaves a weaker
    structure than the one that kept them together.
    """
    shipped = final["shipped"]
    nine = final["the_nine_group_cut_it_came_from"]
    assert nine["above_the_stable_threshold"] > shipped["above_the_stable_threshold"]
    assert nine["mean_stability"] > shipped["mean_stability"]
    # And the repair did improve what it was for: the groups hold together more
    # tightly, which is the measure that does not reward nesting.
    assert shipped["mean_cohesion"] > nine["mean_cohesion"]
    why = final["why_the_shipped_one_is_less_stable"]
    assert "K37" in why and "K38" in why and "Distinct from K01" in why
    assert "revealed rather than what it broke" in why


def test_the_numbers_are_derived_and_the_record_holds_none(final, czech):
    """The grouping is instrument text and the figures are a measurement.

    Keeping them apart is why `czech.json` can be read as what the panel sees
    and this file as what was measured. A figure typed into the record would be
    a number nobody can recompute, which is the shape this project has been
    caught by before.
    """
    assert "Regenerate with research/gen2/cluster_final.py" in final["what_this_is"]
    record = json.dumps(czech["groupings_pragmatic"], ensure_ascii=False)
    for figure in ("0.75", "0.60", "0.6597", "0.6026"):
        assert figure not in record, f"{figure} is typed into the record instead of derived"
    assert len(final["runs_used"]) == 9
    assert final["criteria"] == 45

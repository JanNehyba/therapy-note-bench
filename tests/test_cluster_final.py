"""The figures behind the grouping that is in the sheet, and the guard on them.

`czech.groupings.pragmatic_clusters` carries no number, on purpose: the numbers
live in `clustering/final.json`, which recomputes them from the runs. These
tests hold what bounds the claims -- how many groups clear the stability
threshold, and that each group was compared against a set it could actually
score 1.0 against.

That guard exists because the figures were wrong once. The shipped grouping
leaves four criteria out and was compared against a cut of all forty-five, so
Jaccard charged it for the removals: the weakest group, K13 with K41 and K43,
scored 0.35 against a ceiling of 0.30. A ceiling below 1.0 now means the
comparison set is wrong,
and `test_every_group_was_compared_against_a_set_it_could_match` is the test
that would have caught it.
"""

from __future__ import annotations

import json
import re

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


def test_the_reading_order_is_the_pair_table_and_not_a_reading_of_the_names(final, czech):
    """The sheet's row order has to come from the measurement beside it.

    The investigator asked on 2026-11-16 for the closest criteria to stand side
    by side. A plausible order could have been written out by reading the names
    -- and it would have been a second grouping printed on top of the measured
    one, which is the fault this whole file exists to prevent. So the order is
    a chain over the same pair table `cohesion` averages, and what this pins is
    that it still is one: each group's order opens with that group's closest
    pair, and no criterion is added or lost by the sort.

    `criteria` stays sorted beside it, because the join to `czech.json` is by
    membership and must not depend on how a sheet reads.
    """
    import importlib.util  # noqa: PLC0415
    import sys  # noqa: PLC0415
    from itertools import combinations  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("gen2_cluster_final", GEN2 / "cluster_final.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_final", module)
    spec.loader.exec_module(module)

    pool = sorted(
        {code for row in final["shipped"]["groups"] for code in row["criteria"]}
        | set(final["shipped"]["outside_any_group"])
    )
    assert len(pool) == final["criteria"]
    table = module.shares(module._consensus(), module.runs(), pool)
    for row in final["shipped"]["groups"]:
        order = row["reading_order"]
        assert sorted(order) == row["criteria"], row["group"]
        assert module.chain(table, row["criteria"]) == order, row["group"]
        if len(order) > 2:
            closest = max(combinations(row["criteria"], 2), key=lambda pair: table[pair])
            assert set(order[:2]) == set(closest), row["group"]
    # And the groups themselves read in the order of the one figure that says
    # how much a group is one thing.
    assert final["reading_order"]["groups"] == [
        row["group"] for row in sorted(final["shipped"]["groups"], key=lambda r: -r["cohesion"])
    ]
    assert "cohesion" in final["reading_order"]["groups_ordered_by"]
    # The eight outside stand last and this file claims no order for them.
    assert (
        str(len(final["shipped"]["outside_any_group"]))
        in (final["reading_order"]["what_it_does_not_order"])
    )


def test_six_of_the_eight_groups_clear_the_stability_threshold(final):
    """Enough to publish the grouping with its figures, not enough to call it a structure.

    Hennig's method resamples and compares each group with the nearest group of
    the resample; `fpc::clusterboot` calls 0.75 and above stable, 0.60 to 0.75 a
    pattern whose membership is doubtful, and below 0.60 not to be trusted. The
    resampling unit here is the runs, because the question that matters is
    whether the grouping depends on which models were asked.

    If these counts change the sentences built on them have to be rewritten, in
    `clustering/final.json`, in `czech.groupings_pragmatic` and in the Czech
    document for the co-authors. It was five of eight until 2026-11-16, when the four
    the audit had taken out of groups went back and the count became six.
    """
    assert final["bootstrap"]["unit"] == "the runs"
    assert final["thresholds"]["stable"] == 0.75
    rows = final["shipped"]["groups"]
    assert final["shipped"]["above_the_stable_threshold"] == 6
    assert sum(1 for row in rows if row["verdict"] == "stable") == 6
    assert final["shipped"]["worth_no_trust"] == 1
    assert sum(1 for row in rows if row["verdict"] == "not to be trusted") == 1
    assert "Stability is not validity" in final["thresholds"]["caveat"]
    assert "ordering for reading" in final["what_follows_from_it"]
    assert "6 of the 8 groups clear" in final["what_follows_from_it"]


def test_the_uncertainty_is_in_the_models_and_not_in_the_pool(final):
    """The sentence the co-authors' document makes, with its measurement.

    Resampling the runs and resampling the criteria are two questions, and the
    document says the uncertainty is in the models. That is only sayable while
    the criterion bootstrap sits clearly above the run bootstrap, so the test
    holds the comparison rather than either number.
    """
    shipped = final["shipped"]
    assert final["bootstrap"]["the_other_unit"] == "the criteria"
    assert shipped["mean_stability_over_criteria"] > shipped["mean_stability"] + 0.1
    rows = shipped["groups"]
    assert all(row["stability_over_criteria"] is not None for row in rows)
    assert sum(1 for row in rows if row["stability_over_criteria"] >= 0.75) == 7
    # And the verdicts are the run bootstrap's, not the flattering one's.
    for row in rows:
        by_runs = row["stability_over_runs"] >= final["thresholds"]["stable"]
        assert (row["verdict"] == "stable") is by_runs, row["group"]


def test_the_grouping_s_own_note_quotes_no_figure_the_artefact_lacks(final, czech):
    """The field the first version of this guard did not read.

    `groupings_pragmatic.outside` was bound to the artefact and the note one
    field above it was not, so the same stale pair of distances sat there for
    another day -- "0.24 to 0.28" where the artefact derives 0.26 to 0.32 -- and
    beside them a cohesion of 0.38 that no file held and that does not reproduce:
    computed as the counterfactual the sentence describes it is 0.49.

    The allowed set is wide on purpose. It is every figure this measurement
    derives, so the test does not pin the note's wording; what it catches is a
    figure that exists in no artefact at all, which is what both of those were.
    """
    note = czech["groupings_pragmatic"]["note"]
    standalone = final["the_four_that_stand_outside"]
    allowed = set()
    for row in standalone["criteria"].values():
        for side in ("closest", "second_closest"):
            allowed.add(f"{row[side]['share']:.2f}")
    for row in standalone["what_rehoming_the_unplaceable_four_would_cost"].values():
        allowed.add(f"{row['cohesion_now']:.2f}")
        allowed.add(f"{row['cohesion_after']:.2f}")
    # And the four that went back into a group on 2026-11-16: the note quotes
    # the spread of their shares as the reason they went, so that spread has to
    # be derived too. It was not, and this test said so.
    for row in standalone["these_went_back_into_a_group_on_2026_11_16"].values():
        allowed.add(f"{row['share']:.2f}")
        allowed.add(f"{row['cohesion_without_it']:.2f}")
        allowed.add(f"{row['cohesion_with_it']:.2f}")
    for row in final["shipped"]["groups"]:
        for key in ("cohesion", "stability_over_runs", "stability_over_criteria", "ceiling"):
            allowed.add(f"{row[key]:.2f}")
    quoted = {match.group(0) for match in re.finditer(r"\d\.\d\d?", note)}
    assert quoted, "the note used to carry figures; if it no longer does, say so here"
    assert quoted <= allowed, f"{sorted(quoted - allowed)} is in no artefact"


def test_every_group_was_compared_against_a_set_it_could_match(final, czech):
    """The guard on the mistake this file was corrected for.

    A group is scored against a cut of some set of criteria, and a cut of that
    set can at most draw the group's own members that the set holds. So anything
    the group holds and the comparison set does not is a point no amount of
    stability can win back, and the ceiling says how many: 1.0 means the
    comparison set covers the group, and less than 1.0 means the figure beside
    it is measuring the wrong thing.
    """
    record = czech["groupings_pragmatic"]
    shipped = czech["groupings"][record["grouping"]]
    covered = set().union(*(set(members) for members in shipped.values()))
    assert final["compared_against"]["the_shipped_grouping"] == len(covered)
    assert final["compared_against"]["the_nine_group_cut"] == final["criteria"]
    assert len(covered) < final["criteria"], "the grouping leaves criteria out, which is the trap"
    for row in final["shipped"]["groups"]:
        assert row["ceiling"] == 1.0, row["group"]
    for row in final["the_nine_group_cut_it_came_from"]["groups"]:
        assert row["ceiling"] == 1.0


def test_the_repair_neither_cost_stability_nor_bought_any(final):
    """And the withdrawn claim that it cost stability is recorded, not deleted.

    The nine-group cut asserts what the catalog denies -- K01 with K37 and K38,
    whose definitions both open `Distinct from K01` -- so the repair had to
    happen. What it cost was reported from the mismatched comparison and is
    withdrawn here: cut down to the same thirty-seven criteria and scored
    against the same resamples, the two groupings give the same figure.
    """
    shipped = final["shipped"]
    nine = final["the_nine_group_cut_it_came_from"]
    same = nine["restricted_to_the_criteria_the_shipped_grouping_covers"]
    assert abs(same["mean_stability"] - shipped["mean_stability"]) < 0.05
    assert shipped["above_the_stable_threshold"] >= same["above_the_stable_threshold"]
    # The repair did improve what it was for: the groups hold together more
    # tightly, which is the measure that does not reward nesting.
    assert shipped["mean_cohesion"] > nine["mean_cohesion"]
    assert "why_the_shipped_one_is_less_stable" not in final, "the withdrawn claim is back"
    withdrawn = final["the_measurement_this_file_was_corrected_for"]
    assert "K37" in withdrawn and "K38" in withdrawn and "Distinct from K01" in withdrawn
    assert "neither cost stability nor bought any" in withdrawn
    assert "ceiling of 0.30" in withdrawn


def test_every_figure_the_record_quotes_is_one_the_artefact_derives(final, czech):
    """The eight standalone criteria, where typed prose went stale unnoticed.

    Each reason in `czech.groupings_pragmatic.outside` explains why a criterion
    sits in no group, and four of them quote a distance. Those distances were
    measured against the nine-group version; when the audit changed what the
    groups hold, two of them stopped reproducing -- 0.28 became 0.32 and 0.24
    became 0.26 -- and nothing noticed for three days, because no test read the
    prose. This one does: every decimal in a reason has to be a figure the
    artefact derives for that same criterion.
    """
    outside = czech["groupings_pragmatic"]["outside"]
    derived = final["the_four_that_stand_outside"]["criteria"]
    assert set(derived) == set(outside)
    for code, reason in outside.items():
        figures = {match.group(0) for match in re.finditer(r"\d\.\d\d", reason)}
        if not figures:
            continue
        row = derived[code]
        allowed = {f"{row[side]['share']:.2f}" for side in ("closest", "second_closest")}
        assert figures <= allowed, f"{code}: {sorted(figures)} is not in {sorted(allowed)}"


def test_a_distance_that_rests_on_few_runs_says_so(final, czech):
    """An absence is not a measurement, and a thin denominator is an absence.

    A pair's share is the runs that grouped it over the runs that placed both,
    so a criterion most clusterings left unplaced has a distance computed from a
    handful of answers. K08 was placed by one of the eight model runs, and its
    0.80 to the safety group rests on that one run. The record now says so, and
    the artefact publishes the denominator next to every share.
    """
    derived = final["the_four_that_stand_outside"]["criteria"]
    for code, row in derived.items():
        low, high = row["closest"]["runs_behind_each_pair"]
        assert 0 <= low <= high <= 9, code
        placed = row["model_runs_that_placed_it"]
        assert row["model_runs"] == 8
        assert placed + row["model_runs_answering_no_property_settles_it"] <= 8
        if placed <= 4:
            # Thin evidence has to be named where the reason is read, not only here.
            reason = czech["groupings_pragmatic"]["outside"][code]
            assert "rests on" in reason or "single run" in reason, code
    assert derived["K08"]["closest"]["runs_behind_each_pair"] == [1, 1]
    assert derived["K08"]["model_runs_that_placed_it"] == 1


def test_the_numbers_are_derived_and_the_record_holds_none(final, czech):
    """The grouping is instrument text and the figures are a measurement.

    Keeping them apart is why `czech.json` can be read as what the panel sees
    and this file as what was measured. A figure typed into the record would be
    a number nobody can recompute, which is the shape this project has been
    caught by before.
    """
    assert "Regenerate with research/gen2/cluster_final.py" in final["what_this_is"]
    record = json.dumps(czech["groupings_pragmatic"], ensure_ascii=False)
    for figure in ("0.75", "0.60", "0.6597", "0.7655"):
        assert figure not in record, f"{figure} is typed into the record instead of derived"
    assert len(final["runs_used"]) == 9
    assert final["criteria"] == 45


def test_the_three_the_grouping_leaves_to_the_authors_are_derived_and_undecided(final, czech):
    """The agenda the document used to carry, bound to the artefacts behind it.

    It lived in a document for the authors until D41 stripped that document for
    the panel, and a question with no artefact is a question that gets lost or
    silently answered. Which three are on the list is a judgement; every figure
    beside them is derived, so this test fails rather than letting one drift.
    """
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("gen2_cluster_final", GEN2 / "cluster_final.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_final", module)
    spec.loader.exec_module(module)

    block = final["what_the_authors_have_to_decide"]
    assert tuple(block["criteria"]) == module.FOR_THE_AUTHORS
    assert "not taken place" in block["status"]
    assert "None of the three is decided" in block["status"]
    # And what D46 did settle, because the sentence above is a substring that
    # stayed true while the thing it describes changed underneath it: the
    # investigator left K08 and K23 outside the groups on 2026-11-16, so the
    # status has to say which half of their question that answered.
    assert "D46" in block["status"]
    for code in ("K08", "K23"):
        assert "rated outside a group" in block["criteria"][code]["what_d46_settled"]
        assert "not where it sits" in block["criteria"][code]["question"]
    assert "block" in block["criteria"]["K34"]["question"]
    assert "what_d46_settled" not in block["criteria"]["K34"]

    # The two unplaceable ones repeat no figure: each is read from the block
    # that derives the distances, so the two cannot disagree.
    outside = final["the_four_that_stand_outside"]["criteria"]
    for code in ("K08", "K23"):
        row = block["criteria"][code]
        source = outside[code]
        assert row["placed_by_model_runs"] == source["model_runs_that_placed_it"]
        assert row["of_model_runs"] == source["model_runs"]
        assert row["closest_share"] == source["closest"]["share"]
        assert row["closest_share_rests_on_runs"] == source["closest"]["runs_behind_each_pair"]
        # The point of the entry: the share rests on fewer runs than the pool has.
        assert max(row["closest_share_rests_on_runs"]) < row["of_model_runs"]

    # K34's question is that two tracked records put it in different places.
    k34 = block["criteria"]["K34"]
    shipped = czech["groupings"][czech["groupings_pragmatic"]["grouping"]]
    group_of = {code: name for name, members in shipped.items() for code in members}
    assert k34["block_on_the_sheet"] == czech["panel_sheet"]["blocks"]["of"]["K34"]
    assert k34["group_in_the_measured_grouping"] == group_of["K34"]
    assert k34["block_on_the_sheet"] == "obsah"
    assert k34["group_in_the_measured_grouping"] != "obsah"

    catalog = json.loads((GEN2 / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    entry = next(c for c in catalog["candidates"] if c["id"] == "K34")
    assert k34["mode_the_catalog_states"] == entry["mode"]
    assert k34["inputs_the_catalog_states"] == entry["inputs"]
    assert "not yet defined" in k34["mode_the_catalog_states"]

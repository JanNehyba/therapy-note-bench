"""What the pragmatic runs agree on, and the one comparison the exercise exists for.

The investigator's rule on 2026-11-05 was that semantic and pragmatic similarity
are two different things. Both sides are now measured on the same criteria and
the same recorded claims, so the rule is a finding rather than a position: the
semantic side cannot tell an overlap from a tension and this one can.

These tests hold that comparison, the shares that support it, and the places
where the answer is "no property settles this" -- which is an answer the prompt
asks for in those words, and which the catalog's own prose agrees with.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest

from tnb.config import REPO_ROOT

GEN2 = REPO_ROOT / "research" / "gen2"
CONSENSUS = GEN2 / "clustering" / "consensus.json"
SEMANTIC = GEN2 / "clustering" / "semantic.json"
RUNS = GEN2 / "clustering" / "pragmatic-runs.json"


@pytest.fixture(scope="module")
def module():
    sys.path.insert(0, str(REPO_ROOT / "packages" / "therapy-note-eval-core" / "src"))
    spec = importlib.util.spec_from_file_location(
        "gen2_cluster_consensus", GEN2 / "cluster_consensus.py"
    )
    found = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_consensus", found)
    spec.loader.exec_module(found)
    return found


@pytest.fixture(scope="module")
def stored():
    return json.loads(CONSENSUS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def runs():
    payload = json.loads(RUNS.read_text(encoding="utf-8"))
    return [r for r in payload["runs"] if not r.get("failed") and r.get("of")]


def test_the_pragmatic_side_separates_an_overlap_from_a_tension(stored):
    """The measured reason the two sides are kept apart, and it had to be measured.

    A tension is two criteria competing for one resource: the clearest case of
    two things that are not the same. Semantically they sit where the claimed
    overlaps sit, which is in `semantic.json` and tested beside it. Here the
    claimed overlaps are grouped together far more often than tensions are, and
    both stand above the share any pair of criteria gets.

    Eight tension pairs is a small number and the artefact reports the n with
    every mean. What this asserts is the ordering, which is the claim.
    """
    claims = stored["against_recorded_claims"]
    baseline = claims["all_pairs"]["mean_share_together"]
    overlaps = claims["overlaps_claimed"]["mean_share_together"]
    tensions = claims["tensions"]["mean_share_together"]

    assert overlaps > tensions > baseline, (
        f"claimed overlaps {overlaps}, tensions {tensions}, every pair {baseline}: the "
        "ordering this artefact's reading rests on no longer holds"
    )
    assert overlaps > 2 * baseline, "the catalog's claims no longer stand out from the pool"
    assert claims["tensions"]["pairs_in_the_pool"] == 8
    assert claims["overlaps_claimed"]["pairs_in_the_pool"] > 50


def test_the_semantic_side_could_not_make_that_separation(stored):
    """Which is what makes the sentence above worth writing.

    Read from the semantic artefact rather than restated, so the two cannot
    drift: there, the distance between tensions and claimed overlaps is smaller
    than the distance between claimed overlaps and the whole pool. In other
    words, semantically a tension looks like an overlap.
    """
    semantic = json.loads(SEMANTIC.read_text(encoding="utf-8"))
    for run in semantic["runs"]:
        dev = run["against_the_development_set"]
        claimed = dev["overlaps_claimed"]["median"]
        gap_to_tension = abs(dev["tensions"]["median"] - claimed)
        gap_to_pool = abs(dev["all_pairs"]["median"] - claimed)
        assert gap_to_tension < gap_to_pool, run["model"]


def test_the_investigator_s_own_pairs_score_highest_of_all(stored):
    """He read all forty-eight criteria aloud on 2026-10-26 and named pairs.

    Of the three recorded sources his are the ones the models agree with most,
    which is worth knowing before the panel votes -- and worth knowing in
    detail, because the grammar group he proposed does not hold as one thing.
    """
    claims = stored["against_recorded_claims"]
    assert (
        claims["merge_proposals"]["mean_share_together"]
        > claims["overlaps_claimed"]["mean_share_together"]
    )
    assert claims["merge_proposals"]["pairs_in_the_pool"] == 7


def test_every_share_carries_the_number_of_runs_behind_it(stored, runs):
    """A pair comparable in two runs and in eight are not the same evidence.

    A criterion the models placed under no property is not comparable in that
    run, so the denominator moves from pair to pair and may not be dropped.
    """
    for row in stored["pairs_together_in_every_comparable_run"]:
        assert row["runs"] >= len(runs) - 2, row["pair"]
        assert len(row["labels"]) == 2 and all(row["labels"])
    for name, row in stored["against_recorded_claims"].items():
        if row is not None:
            assert row["pairs_in_the_pool"] >= 1, name
    agree = stored["agreement"]
    for row in agree["pairs_of_runs"]:
        assert row["criteria_compared"] >= 3
        assert -1.0 <= row["ari"] <= 1.0
    assert agree["within_one_model_n"] and agree["across_families_n"]


def test_the_groups_are_partly_the_model_s_and_the_artefact_says_so(stored):
    """Two runs of one model differ only in the order the criteria were listed.

    Agreement is chance-corrected, so these are not percentages. Neither figure
    is near one: the order alone moves the result, and changing the family moves
    it more. A reading that called these groups stable would be wrong, and the
    artefact carries the sentence that says how to read them.
    """
    agree = stored["agreement"]
    within = agree["within_one_model_mean"]
    across = agree["across_families_mean"]
    assert within is not None and across is not None
    assert within > across, "order-only runs should agree at least as well as different families"
    assert within < 0.9, "if one model now reproduces itself, the reading has to be rewritten"
    assert "the grouping is the model's" in agree["how_to_read_it"]


def test_risk_and_safety_is_the_criterion_nothing_will_place(stored):
    """Seven runs of eight answered that no listed property settles it.

    The catalog says the same thing in its own prose and has from the start:
    K08's overlaps read `Runs through K01, K05, K06`. So the models and the
    catalog agree about a criterion that is not a property of a note beside
    others but a concern cutting across them -- which is a finding about the
    instrument and not a failure of the clustering.
    """
    resists = {row["criterion"]: row for row in stored["criteria_that_resist_placement"]}
    assert "K08" in resists
    worst = max(
        resists.values(),
        key=lambda row: row["no_property_settles_it"] + row["runs_across_properties"],
    )
    assert worst["criterion"] == "K08", f"{worst['criterion']} now resists most"
    assert worst["no_property_settles_it"] >= 6

    catalog = json.loads((GEN2 / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    k08 = next(c for c in catalog["candidates"] if c["id"] == "K08")
    assert k08["overlaps"].startswith("Runs through"), (
        "the catalog no longer calls K08 cross-cutting, so the convergence this test "
        "reports is not there to report"
    )


def test_the_artefact_is_what_the_runs_say_today(module, stored, runs):
    """Pure computation over the stored runs, so a hand edit has to fail here."""
    shares = module.co_clustering(runs)
    semantic = module._semantic_module()
    assert module.against_recorded_claims(shares, semantic) == stored["against_recorded_claims"]
    assert module.agreement(runs, semantic.adjusted_rand) == stored["agreement"]
    assert module.against_the_semantic_side(shares) == stored["against_the_semantic_side"]


def test_nothing_here_claims_to_be_the_sheet_column(stored):
    """Three reasons, and each of them is still true.

    The Czech names are a model's drafts and Czech leaving this project is
    written and read back; no opponent has tried to break these groups; and the
    criterion the protocol designates is the raters' own answers on the
    Podobnost tab, which do not exist.
    """
    assert "not the cluster column" in stored["what_it_is_not"].lower()
    assert "drafts" in stored["what_it_is_not"]
    assert "opponent" in stored["what_it_is_not"]
    assert "Podobnost" in stored["what_it_is_not"]

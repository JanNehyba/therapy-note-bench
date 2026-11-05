"""The catalog's claims about criteria relating to each other, read as pairs.

`overlaps` has been on all forty-eight candidates since the catalog was written
and nothing read one; `tensions` arrived on 2026-11-02 and nothing validated
one. These tests hold the reading, and the one that matters is the third: the
prose names a criterion in order to *distinguish* it as well as to join it, and
a parser that treats a remark as a positive claim writes down the opposite of
what the sentence says.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest

from tnb.config import REPO_ROOT

MODULE = REPO_ROOT / "research" / "gen2" / "criterion_pairs.py"
ARTEFACT = REPO_ROOT / "research" / "gen2" / "criterion-pairs.json"


@pytest.fixture(scope="module")
def pairs_mod():
    sys.path.insert(0, str(REPO_ROOT / "research" / "gen2" / "catalog"))
    spec = importlib.util.spec_from_file_location("gen2_criterion_pairs", MODULE)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_criterion_pairs", module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(pairs_mod):
    return pairs_mod.build(pairs_mod.catalog_mod.load())


def test_the_committed_artefact_is_what_the_catalog_says_today(pairs_mod, built):
    """Derived, so a hand edit or a drifted catalog has to fail here.

    The artefact's whole value is its date: it was read out of prose written
    before any clustering and before the panel answered anything. A copy that
    no longer matches the prose is a dated claim about nothing.
    """
    stored = json.loads(ARTEFACT.read_text(encoding="utf-8"))
    assert stored == built, (
        "research/gen2/criterion-pairs.json is not what the catalog says; "
        "rebuild it with `python research/gen2/criterion_pairs.py --write`"
    )
    assert not pairs_mod.problems(
        pairs_mod.catalog_mod.load(), built["overlaps"], built["tensions"]
    )


def test_a_range_becomes_one_pair_per_criterion_and_stays_traceable(built):
    """`K02-K04` is one piece of prose and three claims.

    Each of the three carries the fragment it was read out of, so somebody
    checking the artefact against the catalog can find the words that produced
    it rather than taking the expansion on trust.
    """
    from_k01 = [p for p in built["overlaps"] if p["from"] == "K01"]
    assert [p["to"] for p in from_k01] == ["K02", "K03", "K04"]
    assert {p["verbatim"] for p in from_k01} == {"K02-K04"}
    assert {p["where"] for p in from_k01} == {"list"}


def test_a_criterion_named_to_be_distinguished_is_not_a_positive_claim(built):
    """The one case that would make this artefact lie.

    K11's economy reads "K05, K12; repetition is K31 and density K29." The two
    codes after the semicolon are what economy is *not*, and appending them to
    the overlap list would record the opposite of the sentence. They are carried
    -- they are real adjacencies, and dropping them loses what was being
    distinguished -- with the segment they came from, so a consumer taking only
    `where == "list"` gets the positive claims and nothing else.
    """
    from_k11 = {p["to"]: p["where"] for p in built["overlaps"] if p["from"] == "K11"}
    assert from_k11 == {"K05": "list", "K12": "list", "K31": "remark", "K29": "remark"}

    listed = [p for p in built["overlaps"] if p["where"] == "list"]
    assert ("K11", "K31") not in {(p["from"], p["to"]) for p in listed}
    assert built["counts"]["overlap_pairs_from_a_remark"] == 2

    # And the entry is flagged for a person to read, with the reason.
    flagged = {entry["candidate"]: entry for entry in built["entries_to_read"]}
    assert flagged["K11"]["codes_in_the_remark"] == ["K31", "K29"]
    assert "semicolon" in flagged["K11"]["why"]


def test_a_direction_in_the_prose_survives_the_reading(built):
    """ "Encompasses" and "runs through" are not "overlaps with".

    Three of the forty-eight strings lead with a verb that says which way the
    relation runs. Flattening them would turn a claim that K21 contains three
    criteria into a claim that it sits beside them.
    """
    leads = {p["from"]: p["lead"] for p in built["overlaps"] if p["lead"]}
    assert leads == {"K08": "Runs through", "K21": "Encompasses", "K27": "A breakdown over"}


def test_the_pairs_are_not_made_symmetric_and_say_which_are(built):
    """The source is one-sided and the artefact reports that rather than hiding it.

    K24 names K13; K13 names K12 and K29 and not K24. A reciprocated pair is a
    stronger claim than a one-sided one, which is the whole reason the
    undirected view carries the flag instead of collapsing both into one row.
    """
    directed = {(p["from"], p["to"]) for p in built["overlaps"]}
    assert ("K24", "K13") in directed
    assert ("K13", "K24") not in directed

    rows = {tuple(row["pair"]): row for row in built["undirected"]["overlaps"]}
    assert rows[("K13", "K24")]["reciprocated"] is False
    assert rows[("K13", "K24")]["named_by"] == ["K24"]
    assert any(row["reciprocated"] for row in built["undirected"]["overlaps"])
    assert (
        built["counts"]["overlap_pairs_reciprocated"] < built["counts"]["overlap_pairs_undirected"]
    ), "if every pair were reciprocated the flag would be measuring nothing"


def test_the_tensions_field_is_validated_here_because_nothing_else_does(pairs_mod, built):
    """Eight pairs, stored on both sides, each naming the resource they compete for.

    The field arrived on 2026-11-02 when the first rater asked how a note could
    satisfy every criterion at once without becoming enormous. `catalog.py`
    requires the top-level policy and checks nothing about the entries: not that
    `with` names a real candidate, not that a pair is recorded from both sides.
    """
    tensions = built["undirected"]["tensions"]
    assert len(tensions) == 8
    assert all(row["reciprocated"] for row in tensions), "a tension is stored on both sides"
    assert all(t["competes_for"] for t in built["tensions"])

    catalog = pairs_mod.catalog_mod.load()
    known = set(pairs_mod.catalog_mod.ids(catalog, "candidates"))
    assert {code for row in tensions for code in row["pair"]} <= known

    # A tension pair is expected *not* to share a cluster, so the payload has to
    # say so: a consumer that reads both lists as "these go together" would
    # score a correct clustering as wrong on eight pairs.
    assert "opposite directions" in built["expectation_for_clustering"]


def test_a_broken_claim_is_reported_rather_than_written(pairs_mod):
    """`--write` refuses, and the checks are not decoration.

    Two faults that would otherwise reach the artefact silently: a code that is
    not a candidate, and a tension recorded on one side only. The second is the
    one the catalog could actually produce, because nothing stops a hand edit
    adding `with` on one criterion and forgetting the other.
    """
    catalog = pairs_mod.catalog_mod.load()
    pairs = [{"from": "K01", "to": "K99", "kind": "overlaps", "where": "list"}]
    found = pairs_mod.problems(catalog, pairs, [])
    assert any("K99 is not a candidate" in line for line in found)

    one_sided = [
        {"from": "K05", "to": "K11", "kind": "tension", "competes_for": "words in the note"}
    ]
    found = pairs_mod.problems(catalog, [], one_sided)
    assert any("one side only" in line for line in found)

    no_resource = [
        {"from": "K05", "to": "K11", "kind": "tension", "competes_for": None},
        {"from": "K11", "to": "K05", "kind": "tension", "competes_for": None},
    ]
    found = pairs_mod.problems(catalog, [], no_resource)
    assert any("names no resource" in line for line in found)


def test_the_artefact_says_it_is_not_the_criterion(built):
    """The raters' answers are, and they do not exist yet.

    The investigator said so on 2026-11-05 and the protocol already had it: a
    pair any rater names is reported with their wording, a pair two or more name
    is published as a candidate duplicate and compared with `overlaps`, and
    nothing is merged in this round. An artefact that let itself be read as the
    criterion would make the comparison circular, because this one is ours.
    """
    assert "Podobnost" in built["what_it_is_not"]
    assert "do not exist yet" in built["what_it_is_not"]
    assert "development set" in built["what_it_is_not"]
    assert built["built_on"] == "2026-11-05"
    assert "before any clustering" in built["why_the_date_matters"]

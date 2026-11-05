"""The semantic clustering the protocol declared, and the lines it must not cross.

`protocol.clustering` has declared this since version 1.0.0 and
`cluster_definitions` has implemented it just as long; it ran on the real pool
for the first time on 2026-11-05, because the declared entry point needs a study
in a store that generation 2 never created. These tests hold the run itself and,
more importantly, hold it to being the semantic side: a clustering of what
definitions mean is not a clustering of how criteria behave, and the artefact
may not be read as the column on a rater's sheet.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest

from tnb.config import REPO_ROOT

GEN2 = REPO_ROOT / "research" / "gen2"
MODULE = GEN2 / "cluster_semantic.py"
ARTEFACT = GEN2 / "clustering" / "semantic.json"


@pytest.fixture(scope="module")
def semantic():
    sys.path.insert(0, str(REPO_ROOT / "packages" / "therapy-note-eval-core" / "src"))
    spec = importlib.util.spec_from_file_location("gen2_cluster_semantic", MODULE)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_semantic", module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def stored():
    return json.loads(ARTEFACT.read_text(encoding="utf-8"))


def test_the_declared_method_runs_on_the_real_pool(semantic, stored):
    """It had run on one two-construct fixture with synthetic vectors, and nothing else.

    The vectors are tracked, so this is reproducible offline and a drift in the
    registry, the embeddings or the method has to fail here. A rebuild that
    cannot reproduce the committed tree means the artefact describes a
    clustering nobody can get back.
    """
    from therapy_note_eval.registry import load_registry
    from therapy_note_eval.research import cluster_definitions

    raw = (GEN2 / "catalog" / "draft-registry.json").read_text(encoding="utf-8")
    registry = load_registry(json.loads(raw))
    assert len(registry.constructs) == 48

    for run in stored["runs"]:
        path = GEN2 / "embeddings" / f"criterion-embeddings-{run['model']}.json"
        embeddings = json.loads(path.read_text(encoding="utf-8"))
        again = cluster_definitions(registry, embeddings)
        assert again["linkage"] == run["linkage"], run["model"]
        assert again["construct_ids"] == run["construct_ids"]
        assert again["review_pairs"] == run["review_pairs"]
        assert run["registry_revision"] == registry.revision


def test_the_thirty_review_pairs_the_protocol_asks_for_are_there_and_unanswered(stored):
    """`human_pairs` is nearest ten, middle ten, random ten, and nobody has decided one.

    The slots are what the protocol asked for and the artefact must carry them
    empty: a pair with a verdict nobody gave is the fault this whole exercise is
    guarding against.
    """
    for run in stored["runs"]:
        strata = [pair["stratum"] for pair in run["review_pairs"]]
        assert len(strata) == 30, run["model"]
        assert strata.count("nearest") == 10
        assert strata.count("middle") == 10
        assert strata.count("random") == 10
        for pair in run["review_pairs"]:
            assert pair["merge"] is None and pair["reviewer"] is None and pair["reason"] == ""


def test_the_development_set_counts_only_the_positive_claims(semantic, stored):
    """A pair named after a semicolon is one the catalog distinguishes.

    K11 reads "K05, K12; repetition is K31 and density K29", so K31 and K29 are
    what economy is not. Counting them among the claimed overlaps would score a
    clustering as wrong for keeping apart what the catalog says is apart.
    """
    groups = semantic.development_set()
    assert ("K11", "K31") not in groups["overlaps_claimed"]
    # And it is not merely distinguished either: K31's own entry lists K11 as an
    # overlap, so the pair is claimed from one side and set apart from the other.
    # Both remark pairs turned out to be that, which is why nothing is left in
    # `overlaps_distinguished` -- an emptiness worth asserting, because if a
    # remark pair ever appears that is *only* distinguished, it belongs there and
    # not in the contradictions.
    assert ("K11", "K31") in groups["overlaps_contradicted"]
    assert ("K11", "K29") in groups["overlaps_contradicted"]
    assert groups["overlaps_distinguished"] == set()
    assert len(groups["tensions"]) == 8
    assert len(groups["merge_proposals"]) == 7

    for run in stored["runs"]:
        dev = run["against_the_development_set"]
        assert dev["overlaps_claimed"]["n"] == len(groups["overlaps_claimed"])
        assert dev["all_pairs"]["n"] == 48 * 47 // 2
        # Every group reports its own n, because a median over eight pairs and a
        # median over a thousand are not the same kind of number and the reader
        # has to be able to see which is which.
        for name in ("overlaps_claimed", "tensions", "merge_proposals"):
            assert dev[name]["n"] >= 1, name


def test_the_recorded_claims_sit_closer_than_random_but_not_far(stored):
    """What the first use of the development set actually found.

    The catalog's claimed overlaps are nearer in the tree than pairs drawn from
    the whole pool, in both embedders and in the same direction, so the prose
    carries some signal about the definitions. It is not a large separation and
    the artefact does not call it one.
    """
    for run in stored["runs"]:
        dev = run["against_the_development_set"]
        assert dev["overlaps_claimed"]["median"] < dev["all_pairs"]["median"], run["model"]
        assert dev["overlaps_claimed"]["mean"] < dev["all_pairs"]["mean"], run["model"]


def test_the_embeddings_do_not_tell_an_overlap_from_a_tension(stored):
    """The measured reason the sheet column is not drawn from these vectors.

    A tension pair is two criteria that compete for one resource: satisfying one
    makes the other worse, so they are the clearest case of two criteria that are
    *not* the same thing. In both embedders they sit about where the claimed
    overlaps sit. Eight pairs is a small number and this asserts only the shape
    the artefact reports, not a tested difference -- but the shape holds in two
    models of different families and dimensions, which is why it is written down.
    """
    for run in stored["runs"]:
        dev = run["against_the_development_set"]
        claimed = dev["overlaps_claimed"]["median"]
        tension = dev["tensions"]["median"]
        assert abs(tension - claimed) < (dev["all_pairs"]["median"] - claimed), (
            f"{run['model']}: tensions are further from claimed overlaps than claimed "
            "overlaps are from the pool, so this finding no longer holds and the "
            "artefact's interpretation has to be rewritten"
        )
        assert dev["tensions"]["n"] == 8


def test_the_declared_method_leaves_one_cluster_holding_most_of_the_pool(stored):
    """Jan's worry, measured in the method the protocol declares.

    He expected singletons and oversaturated clusters. Average linkage over a
    tight distance distribution gives exactly that: at every depth from three to
    twelve the primary run has one group with most of the criteria in it and
    several of one. It is the behaviour the LLM clustering literature reports
    beating, and it is why this side is a baseline rather than an answer.
    """
    primary = next(run for run in stored["runs"] if run["role"] == "primary")
    shares = [primary["cuts"][str(k)]["largest_share"] for k in stored["cuts_reported"]]
    assert min(shares) > 0.33, "the largest cluster no longer dominates; rewrite the reading"
    assert max(shares) > 0.8
    assert all(primary["cuts"][str(k)]["singletons"] >= 1 for k in stored["cuts_reported"])
    assert "0.875" in stored["what_the_cuts_show"], "the reading quotes a figure it no longer has"
    assert "0.417" in stored["what_the_cuts_show"]


def test_the_two_embedders_disagree_where_anybody_would_cut(stored):
    """So the organisation at those depths is partly the embedder's, not the definitions'.

    Agreement is chance-corrected, so 0 is what two unrelated partitions score
    and 1 is identity. It is highest at the shallowest cut and falls away by the
    depth at which a reader would want five or ten groups.
    """
    agreement = stored["agreement_between_embedders"]
    assert set(agreement) == {str(k) for k in stored["cuts_reported"]}
    scores = [list(row.values())[0] for row in agreement.values()]
    assert all(-1.0 <= score <= 1.0 for score in scores)
    assert max(scores) < 0.9, "the two embedders now agree; the reading has to be rewritten"
    deep = [list(agreement[str(k)].values())[0] for k in stored["cuts_reported"] if k >= 7]
    assert max(deep) < 0.6, "disagreement at the useful depths is what justifies the baseline"


def test_the_artefact_refuses_to_be_read_as_the_sheet_column(stored):
    """The one thing it must never become.

    The investigator drew the line on 2026-11-05: semantic and pragmatic
    similarity are two different things. The pair that shows it is K13 against
    K24 -- alike in wording, opposite in reader -- and it is named in the
    artefact so that nobody has to take the distinction on trust.
    """
    assert "K13" in stored["what_it_is_not"] and "K24" in stored["what_it_is_not"]
    assert "not pragmatic" in stored["what_it_is_not"].lower()
    assert "sheet" in stored["what_it_is_not"]
    assert "study" in stored["why_it_had_not_run"]
    for run in stored["runs"]:
        assert "Semantic organization only" in run["interpretation"]


def test_the_agreement_measure_is_the_coefficient_it_claims_to_be(semantic):
    """Written here rather than imported, so it is checked rather than trusted.

    Identity scores one, a partition against its own relabelling scores one, and
    two partitions that carry no information about each other score about zero.
    Without this the artefact's only cross-embedder number would rest on
    fifteen lines nobody tested.
    """
    assert semantic.adjusted_rand([1, 1, 2, 2], [1, 1, 2, 2]) == 1.0
    assert semantic.adjusted_rand([1, 1, 2, 2], [7, 7, 9, 9]) == 1.0
    assert semantic.adjusted_rand([1, 2, 1, 2], [1, 1, 2, 2]) == pytest.approx(-0.5)
    assert semantic.adjusted_rand([1, 1, 1, 1], [1, 2, 3, 4]) == pytest.approx(0.0)
    many = semantic.adjusted_rand(list(range(10)) * 2, [0] * 10 + [1] * 10)
    assert -0.2 < many < 0.2

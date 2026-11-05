# -*- coding: utf-8 -*-
"""The clustering the protocol declared in version 1.0.0, run for the first time.

`protocol.clustering` has said since the beginning how the criteria are to be
organised semantically, and `therapy_note_eval.research.cluster_definitions`
implements it exactly: cosine distance, average linkage, a digest binding every
vector to the definition it was made from, and the thirty review pairs --
nearest ten, middle ten, random ten -- that `human_pairs` asks for. Until
2026-11-05 it had run on one two-construct test fixture with synthetic vectors
and never on the pool.

**Why it never ran.** The declared entry point needs a study in a store:
`research.command` reaches `active = study(store, args.study)` before the
cluster branch, and this project keeps generation 2 in JSON artefacts under
`research/gen2/` rather than in that workspace, so there is no study to name.
The method itself took the real pool on the first attempt. So this calls the
function and writes a JSON artefact, like everything else here, and the gap is
recorded rather than papered over by building a workspace nobody asked for.
(The function's own docstring calls the command `tne research cluster`; the
entry point is `therapy-note-eval`.)

**This is the semantic side and it is not the sheet column.** Two definitions
that mean the same thing are not two criteria that behave the same way in use.
K13 and K24 read alike -- both ask who can understand the note -- and have
opposite readers and opposite evidence; a clustering drawn from the definitions
puts them together and answers the first rater's duplicate question wrongly.
What this is for is to be compared against: the pragmatic clustering's value is
partly in where it departs from here, and a departure cannot be reported
without this side existing.

**Two embedders, and the tree is cut at many depths rather than one.** Choosing
a number of clusters is the granularity question, which the protocol does not
answer and which this artefact must not answer by picking quietly. So every cut
from three to twelve is reported, with the agreement between the two embedders
at each: a depth where two different models disagree about the membership is a
depth where the organisation is the embedder's and not the definitions'.

**And the first use of the development set.** `criterion-pairs.json` holds the
claims the catalog and the investigator made before any of this existed. If
those claims say anything about the definitions, the pairs they name sit closer
in this tree than pairs drawn at random; if they do not, that is worth knowing
before a model is asked to cluster anything. The tensions are expected to sit
*apart*, because two criteria competing for one resource are not the same thing.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REGISTRY = HERE / "catalog" / "draft-registry.json"
EMBEDDINGS = HERE / "embeddings"
PAIRS = HERE / "criterion-pairs.json"
OUT_DIR = HERE / "clustering"

sys.path.insert(0, str(REPO / "packages" / "therapy-note-eval-core" / "src"))
from therapy_note_eval.registry import load_registry  # noqa: E402
from therapy_note_eval.research import cluster_definitions  # noqa: E402

#: The depths reported. Three is the smallest cut that is not a bisection and
#: twelve is already more groups than the five `our_groups` names, so the range
#: covers every reading anybody has proposed for this pool.
CUTS = tuple(range(3, 13))


def pairs_of(ids: list[str]) -> list[tuple[str, str]]:
    """Every unordered pair, in the order `pdist` condenses them."""
    return [(ids[i], ids[j]) for i in range(len(ids)) for j in range(i + 1, len(ids))]


def adjusted_rand(left: list[int], right: list[int]) -> float:
    """Agreement between two partitions of the same items, chance-corrected.

    Written here rather than imported: scikit-learn is not a dependency of this
    project and one coefficient is not a reason to make it one. The formula is
    the contingency-table form, which is exact and not an approximation.
    """

    def choose2(value: int) -> float:
        return value * (value - 1) / 2

    cells = Counter(zip(left, right, strict=True))
    rows = Counter(left)
    cols = Counter(right)
    index = sum(choose2(v) for v in cells.values())
    by_row = sum(choose2(v) for v in rows.values())
    by_col = sum(choose2(v) for v in cols.values())
    total = choose2(len(left))
    expected = by_row * by_col / total if total else 0.0
    largest = (by_row + by_col) / 2
    if largest == expected:
        return 1.0
    return (index - expected) / (largest - expected)


def condensed(embeddings: dict, ids: list[str]) -> list[float]:
    """The cosine distances the declared function computes, reproduced exactly.

    Reproduced rather than taken on trust: the function returns a linkage and
    thirty of the distances, and the cophenetic comparison needs all of them.
    `main` checks that this reproduction yields the function's own linkage, so
    the distances used below are the distances it used.
    """
    from scipy.spatial.distance import pdist

    rows = []
    for code in ids:
        values = embeddings["vectors"][code]["values"]
        length = math.sqrt(sum(v * v for v in values))
        rows.append([v / length for v in values])
    return list(pdist(rows, metric="cosine"))


def development_set() -> dict[str, set[tuple[str, str]]]:
    """The claims recorded before any clustering existed, as unordered pairs.

    `overlaps_claimed` is the clean positive claim only, and it is clean in two
    ways. A pair named after a semicolon is one the catalog is distinguishing,
    not joining, so counting it would score a correct clustering as wrong. And
    two pairs are claimed from one side and set apart from the other -- K11
    against K29 and K11 against K31, which `criterion-pairs.json` reports under
    `claimed_one_way_and_distinguished_the_other`. No clustering can satisfy
    both sentences, so they are their own group rather than evidence either way.
    """
    payload = json.loads(PAIRS.read_text(encoding="utf-8"))
    claimed = {
        tuple(sorted((p["from"], p["to"])))
        for p in payload["overlaps"]
        if p["where"] == "list"
    }
    remarked = {
        tuple(sorted((p["from"], p["to"])))
        for p in payload["overlaps"]
        if p["where"] == "remark"
    }
    contradicted = {
        tuple(sorted(row["pair"]))
        for row in payload["claimed_one_way_and_distinguished_the_other"]
    }
    return {
        "overlaps_claimed": claimed - contradicted,
        "overlaps_distinguished": (remarked - claimed) - contradicted,
        "overlaps_contradicted": contradicted,
        "tensions": {tuple(sorted((p["from"], p["to"]))) for p in payload["tensions"]},
        "merge_proposals": {
            tuple(sorted(row["pair"])) for row in payload["undirected"]["merge_proposals"]
        },
    }


def _spread(values: list[float]) -> dict | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )
    return {
        "n": len(ordered),
        "median": round(median, 4),
        "mean": round(sum(ordered) / len(ordered), 4),
        "min": round(ordered[0], 4),
        "max": round(ordered[-1], 4),
    }


def against_the_development_set(ids: list[str], distances: list[float]) -> dict:
    """Do the recorded claims say anything about the definitions?

    The comparison is each group of named pairs against every pair in the pool.
    No threshold and no verdict: the numbers are reported and the reader decides
    whether a difference of that size is worth anything, because nobody has
    measured what size would be.
    """
    by_pair = dict(zip(pairs_of(ids), distances, strict=True))
    groups = development_set()
    out = {"all_pairs": _spread(list(by_pair.values()))}
    for name, chosen in groups.items():
        present = [by_pair[pair] for pair in sorted(chosen) if pair in by_pair]
        out[name] = _spread(present)
        missing = sorted(pair for pair in chosen if pair not in by_pair)
        if missing:
            out[f"{name}_not_in_the_pool"] = [list(pair) for pair in missing]
    return out


def run(model_file: Path, registry) -> dict:
    embeddings = json.loads(model_file.read_text(encoding="utf-8"))
    result = cluster_definitions(registry, embeddings)
    ids = result["construct_ids"]
    distances = condensed(embeddings, ids)

    from scipy.cluster.hierarchy import cophenet, fcluster

    linkage = result["linkage"]
    correlation, _ = cophenet(linkage, distances)
    assignments = {
        k: [int(v) for v in fcluster(linkage, k, criterion="maxclust")] for k in CUTS
    }
    return {
        "model": embeddings["model"],
        "revision": embeddings["revision"],
        "role": embeddings["role"],
        "dimension": embeddings["dimension"],
        "embedding_identity": result["embedding_identity"],
        "embedding_digest": result["embedding_digest"],
        "registry_revision": result["registry_revision"],
        "method": result["method"],
        "distance": result["distance"],
        "seed": result["seed"],
        "construct_ids": ids,
        "linkage": linkage,
        "cophenetic_correlation": round(float(correlation), 4),
        "cuts": {
            str(k): {
                "clusters": len(set(assignments[k])),
                "sizes": sorted(Counter(assignments[k]).values(), reverse=True),
                "singletons": sum(1 for n in Counter(assignments[k]).values() if n == 1),
                # The share in the biggest group, so "one cluster holds most of
                # the pool" is a number in the artefact and not a reading of the
                # sizes list by whoever is looking.
                "largest_share": round(
                    max(Counter(assignments[k]).values()) / len(ids), 3
                ),
                "of": dict(zip(ids, assignments[k], strict=True)),
            }
            for k in CUTS
        },
        "review_pairs": result["review_pairs"],
        "against_the_development_set": against_the_development_set(ids, distances),
        "interpretation": result["interpretation"],
    }


def main() -> int:
    registry = load_registry(json.loads(REGISTRY.read_text(encoding="utf-8")))
    files = sorted(EMBEDDINGS.glob("criterion-embeddings-*.json"))
    if not files:
        raise SystemExit(
            f"no vectors in {EMBEDDINGS.relative_to(REPO).as_posix()}; "
            "run research/gen2/criterion_embeddings.py --write first"
        )

    from scipy.cluster.hierarchy import linkage as relink

    runs = []
    for path in files:
        found = run(path, registry)
        # The distances were reproduced to compute the cophenetic correlation,
        # so check the reproduction against the function's own linkage rather
        # than assuming it. A mismatch means the numbers below describe a tree
        # the declared method did not build.
        embeddings = json.loads(path.read_text(encoding="utf-8"))
        again = relink(condensed(embeddings, found["construct_ids"]), method="average").tolist()
        if [[round(v, 9) for v in row] for row in again] != [
            [round(v, 9) for v in row] for row in found["linkage"]
        ]:
            raise SystemExit(f"{found['model']}: the reproduced distances build a different tree")
        runs.append(found)

    primary = next((r for r in runs if r["role"] == "primary"), runs[0])
    others = [r for r in runs if r is not primary]
    agreement = {
        str(k): {
            other["model"]: round(
                adjusted_rand(
                    [primary["cuts"][str(k)]["of"][c] for c in primary["construct_ids"]],
                    [other["cuts"][str(k)]["of"][c] for c in primary["construct_ids"]],
                ),
                4,
            )
            for other in others
        }
        for k in CUTS
    }

    payload = {
        "what_this_is": (
            "The semantic clustering protocol.clustering declares, run on the real pool for "
            "the first time on 2026-11-05. Cosine distance, average linkage, one run per "
            "embedding model, every cut from three to twelve clusters."
        ),
        "what_it_is_not": (
            "Not pragmatic similarity and not the cluster column on a rater's sheet. Two "
            "definitions that mean the same thing are not two criteria that behave the same "
            "way in use: K13 and K24 read alike and have opposite readers. This side exists "
            "to be compared against, and the comparison is the result."
        ),
        "why_it_had_not_run": (
            "The declared entry point reaches `study(store, args.study)` before the cluster "
            "branch, and generation 2 keeps its records in JSON artefacts here rather than "
            "in that workspace, so there was no study to name. The method itself took the "
            "pool on the first attempt."
        ),
        "built_on": "2026-11-05",
        "cuts_reported": list(CUTS),
        "why_many_cuts": (
            "Choosing a number of clusters is the granularity question and this artefact "
            "must not answer it by picking quietly. Where two different embedders disagree "
            "about membership at a depth, the organisation at that depth is the embedder's."
        ),
        "agreement_between_embedders": agreement,
        "what_the_cuts_show": (
            "An interpretation, with the numbers beside it in every run's `cuts`. At every "
            "depth from three to twelve the primary embedder leaves one cluster holding most "
            "of the pool -- `largest_share` runs from 0.875 down to 0.417 -- beside a handful "
            "of singletons. That is average linkage chaining through a tight distance "
            "distribution, which is what short texts from one domain give an embedder, and it "
            "is the behaviour the LLM clustering literature reports beating. So the declared "
            "method does not hand this pool a usable set of groups, which is a result about "
            "the method on this pool and not a fault in the implementation."
        ),
        "runs": runs,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "semantic.json"
    out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {out.relative_to(REPO).as_posix()}")
    for found in runs:
        dev = found["against_the_development_set"]
        print(
            f"  {found['model']:30} dim {found['dimension']:5} "
            f"cophenetic {found['cophenetic_correlation']:.3f} | "
            f"claimed {dev['overlaps_claimed']['median']:.4f} vs "
            f"all {dev['all_pairs']['median']:.4f} | "
            f"tensions {dev['tensions']['median']:.4f}"
        )
    for k in CUTS:
        print(f"  k={k:2}  agreement {agreement[str(k)]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

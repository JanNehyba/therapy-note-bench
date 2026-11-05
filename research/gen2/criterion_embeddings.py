# -*- coding: utf-8 -*-
"""Vectors for the criteria's definitions: the one input the declared clustering lacks.

`protocol.clustering` has said since version 1.0.0 how the criteria are to be
organised semantically -- cosine distance, average linkage, `explicit
model/revision and exact definition digest per vector` -- and
`therapy_note_eval.research.cluster_definitions` implements exactly that,
including the thirty review pairs the protocol's `human_pairs` asks for. It has
never run on the real pool. The only thing missing is this file: the function
takes **externally prepared** vectors and refuses to guess at them, binding each
one by digest to the definition it was made from.

**This is the semantic side and only the semantic side.** Two criteria whose
definitions mean the same thing are not two criteria that behave the same way in
use, and the investigator said so on 2026-11-05: K37 and K38 are close both ways,
while K13 (comprehensibility for the professional) and K24 (understanding by the
client) read alike and have opposite readers, opposite evidence and no reason to
answer alike. Clusters drawn from these vectors are a baseline to compare the
pragmatic clustering against, never the column on a rater's sheet.

**Two models, not one.** The protocol declares one representation and this
writes a file per model, because the question "is this organisation a property
of the definitions or of the embedder" costs one extra request and otherwise
cannot be asked at all. `nomic-embed-text-v1.5` is the primary and
`qwen3-embedding-4b` the check: different family, different dimension, and both
carry a version in their name, which the roster's rule requires -- an
unversioned alias points somewhere else after the next deployment.

**What `revision` holds, and why it is not a version.** The protocol asks for a
revision per vector and the endpoint publishes none; its metadata is nearly
empty, which this project has recorded from the start. Writing a version string
the endpoint never claimed would be inventing provenance. So `revision` is a
fingerprint: the digest of one fixed probe sentence's vector. It is not what the
model says it is, it is what answered -- and that is the stronger fact, because
it changes if the name starts pointing somewhere else, which is the failure the
roster rule exists for. `tnb models --probe` establishes a chat model's identity
by asking it; an embedding model cannot be asked, and this is the nearest
honest equivalent.

Values are rounded to six decimal places. The vectors are normalised before use
and cosine distance at six places is far below anything a cluster boundary turns
on; it keeps a tracked artefact from being three times the size for digits that
decide nothing.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REGISTRY = HERE / "catalog" / "draft-registry.json"
OUT_DIR = HERE / "embeddings"

sys.path.insert(0, str(REPO / "packages" / "therapy-note-eval-core" / "src"))
from therapy_note_eval.schema import digest  # noqa: E402

#: The day the endpoint was asked. The fingerprint below is a fact about that
#: day: the same name may answer differently after the next deployment.
ASKED_ON = "2026-11-05"

#: Primary first. Both carry a version, because `models.yaml` excludes
#: unversioned aliases from the roster for a reason that applies here too.
MODELS = ("nomic-embed-text-v1.5", "qwen3-embedding-4b")

#: One fixed sentence, embedded alongside the definitions, whose vector digest
#: becomes the recorded revision. Deliberately not a criterion: a probe that
#: changed with the catalog could not tell a redeployed model from a reworded
#: definition.
PROBE = "A fixed sentence, embedded to fingerprint whatever model answered."

#: Six places. See the module docstring: the vectors are normalised before use.
PLACES = 6


def env() -> dict[str, str]:
    """The endpoint and the token, from `.env` alone.

    `models.yaml` is public and names which variable each provider reads; it
    holds no value, and neither does this file.
    """
    found: dict[str, str] = {}
    path = REPO / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                found[key.strip()] = value.strip().strip('"').strip("'")
    for key in ("EINFRA_BASE_URL", "EINFRA_API_TOKEN"):
        value = os.environ.get(key) or found.get(key)
        if not value:
            raise SystemExit(f"{key} is not set; it lives in .env and in no tracked file")
        found[key] = value
    return found


def ask(model: str, texts: list[str], settings: dict[str, str]) -> list[list[float]]:
    """One request for the whole batch.

    One call rather than forty-nine, which is also why concurrency does not
    arise here: e-INFRA rate-limits per API key and this is the investigator's
    personal quota, so the cheapest shape is the right one.
    """
    body = json.dumps({"model": model, "input": texts}).encode("utf-8")
    request = urllib.request.Request(
        settings["EINFRA_BASE_URL"].rstrip("/") + "/embeddings",
        data=body,
        headers={
            "Authorization": f"Bearer {settings['EINFRA_API_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=300) as answer:
        payload = json.loads(answer.read())
    served = payload.get("model")
    if served != model:
        raise SystemExit(f"asked {model!r} and {served!r} answered; the name does not hold")
    rows = sorted(payload["data"], key=lambda row: row["index"])
    if len(rows) != len(texts):
        raise SystemExit(f"{model}: asked for {len(texts)} vectors and got {len(rows)}")
    return [row["embedding"] for row in rows]


def build(model: str, constructs: list[dict], settings: dict[str, str]) -> dict:
    texts = [PROBE] + [c["definition"] for c in constructs]
    vectors = ask(model, texts, settings)
    probe, rest = vectors[0], vectors[1:]
    rounded = [[round(value, PLACES) for value in row] for row in rest]
    sizes = {len(row) for row in rounded} | {len(probe)}
    if len(sizes) != 1:
        raise SystemExit(f"{model}: inconsistent dimensions {sorted(sizes)}")
    fingerprint = digest([round(value, PLACES) for value in probe])
    return {
        "what_this_is": (
            "Vectors for the English definition of every catalog candidate, the input "
            "`therapy_note_eval.research.cluster_definitions` requires and has never had. "
            "Semantic only: see research/gen2/criterion_embeddings.py for why that is not "
            "the same question as pragmatic similarity, and research/gen2/criterion-pairs.json "
            "for the claims a clustering is checked against."
        ),
        "model": model,
        "revision": fingerprint,
        "what_revision_means_here": (
            "Not a version. The endpoint publishes none, and writing one it never claimed "
            "would be inventing provenance. This is the digest of one fixed probe sentence's "
            "vector as served on the date below -- a fingerprint of what answered. It changes "
            "if the name starts pointing at another deployment, which is the failure the "
            "roster's rule against unversioned aliases exists for."
        ),
        "role": "primary" if model == MODELS[0] else "robustness check",
        "asked_on": ASKED_ON,
        "provider": "einfra",
        "dimension": sizes.pop(),
        "decimal_places": PLACES,
        "probe": {"text": PROBE, "vector_digest": fingerprint},
        "registry": REGISTRY.relative_to(REPO).as_posix(),
        "constructs": len(constructs),
        "vectors": {
            c["id"]: {"text_digest": digest(c["definition"]), "values": row}
            for c, row in zip(constructs, rounded, strict=True)
        },
    }


def main() -> int:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    constructs = sorted(registry["constructs"], key=lambda c: c["id"])
    missing = [c["id"] for c in constructs if not (c.get("definition") or "").strip()]
    if missing:
        raise SystemExit(f"no definition to embed for {' '.join(missing)}")
    print(f"{len(constructs)} definitions from {REGISTRY.relative_to(REPO).as_posix()}")

    if "--write" not in sys.argv:
        print("dry run; pass --write to ask the endpoint and write the files")
        return 0

    settings = env()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        try:
            payload = build(model, constructs, settings)
        except urllib.error.HTTPError as error:
            raise SystemExit(f"{model}: HTTP {error.code} {error.reason}") from error
        out = OUT_DIR / f"criterion-embeddings-{model}.json"
        # `newline="\n"`: write_text writes CRLF on this machine and every other
        # artefact here is LF.
        out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            f"wrote {out.relative_to(REPO).as_posix()} | dim {payload['dimension']} | "
            f"{payload['role']} | revision {payload['revision'][:16]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

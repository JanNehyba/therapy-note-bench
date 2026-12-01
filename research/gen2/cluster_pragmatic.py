# -*- coding: utf-8 -*-
"""Clustering the criteria by how they behave in use, not by what they mean.

The investigator drew the line on 2026-11-05: semantic and pragmatic similarity
are two different things and must not be merged. The semantic side is done --
`cluster_semantic.py`, the method the protocol declared -- and it supplies the
measured reason this side has to exist: embeddings of the definitions cannot
tell an overlap from a tension, two criteria that compete for one resource sit
exactly where two that measure the same thing sit, and at every depth one
cluster holds most of the pool.

**What pragmatic means here, operationally.** Two criteria belong together when
a rater's answer to one would predict their answer to the other, a note failing
one would typically fail the other, the same places in the transcript settle
both, and one question could decide both. The goal given to every model says
that in those words and warns against the trap in the other direction: K13 and
K24 both ask who can understand the note, read alike, and have opposite readers
and opposite evidence. The warning is phrased without the codes, so it tells a
model what to avoid without handing it the answer.

**Shape, after GoalEx (Wang, Shang and Zhong, EMNLP 2023) and TnT-LLM (KDD
2024).** A proposer reads all forty-five criteria and the goal and names five to
ten higher-order properties, each with what makes a criterion belong to it
phrased in terms of use. An assigner then places every criterion. GoalEx asks
the assigner per item and selects with integer programming; this asks for the
whole assignment in one call, as TnT-LLM labels, and re-asks only for criteria
the answer missed. That is not a saving of elegance but of the investigator's
personal quota: per-item assignment was forty-five calls a run and this is one.

**Independence is across families, not across repetitions.** Six families --
one model on Azure and five on e-INFRA, every one of them carrying a version in
its name because an unversioned alias points elsewhere after the next
deployment -- and each sees the criteria in two different orders, because the
order alone moves the result. Agreement between two runs of one model says
little; agreement between two families says what this is for.

**The Czech names are not finished text.** Each property carries a Czech name
and the sheet needs one, but Czech that leaves this project is written and read
back, not generated. The artefact marks them as drafts and nothing goes on a
rater's sheet until they have been read.

Input is the English `label` and `definition` from `catalog.json`: the same text
the semantic side embedded, so the two can be compared without the language
confounding it, and the paper is English. The three criteria withdrawn from the
sheet are left out, so the pool is the forty-five a rater actually sees.
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CATALOG = HERE / "catalog" / "catalog.json"
CZECH = HERE / "catalog" / "czech.json"
OUT_DIR = HERE / "clustering"

#: Two providers, one code path: the Azure v1 surface accepts the same bearer
#: header e-INFRA does, checked on 2026-11-05. The e-INFRA base URL is public
#: infrastructure and lives here as it does in `models.yaml`; the Azure base URL
#: is read from the environment. Tokens are named and never held.
PROVIDERS = {
    "einfra": {
        "base_url": "https://llm.ai.e-infra.cz/v1",
        "base_url_env": "EINFRA_BASE_URL",
        "token_env": "EINFRA_API_TOKEN",
    },
    "azure": {
        "base_url": None,
        "base_url_env": "AZURE_OPENAI_BASE_URL",
        "token_env": "AZURE_API_KEY_US_WEST_3",
    },
}

#: One model per family. Every id carries a version, which is the roster's rule:
#: `kimi`, `mini`, `thinker` and `nrp` are aliases e-INFRA also serves and they
#: are excluded for pointing somewhere else after a deployment.
#: Seeds are recorded, not drawn: the order is part of the method and a redrawn
#: order would make two runs incomparable. `gpt-6-astra` gets four because it is
#: served from Azure rather than from e-INFRA, so its calls do not come out of
#: the investigator's e-INFRA quota -- which is the reason to measure
#: order-sensitivity on it rather than on the e-INFRA models.
MODELS = (
    ("azure", "gpt-6-astra", (1, 2, 3, 4)),
    ("einfra", "gpt-oss-120b", (1, 2)),
    ("einfra", "mistral-medium-3.5", (1, 2)),
)

#: Asked on 2026-11-05 and unable to answer, with what happened, because a model
#: list holding only the ones that worked is a claim about the method rather than
#: about the models. A later deployment of the same name may behave differently,
#: which is what the date is for.
COULD_NOT_ANSWER = {
    "glm-5.3-flash": (
        "Spent the whole sixteen-thousand-token budget on thinking and returned an empty "
        "answer, twice, with finish_reason 'length'. Asked again at forty-eight thousand it "
        "timed out at six hundred seconds. It is not broken and this is the documented shape: "
        "the budget goes on thinking. It cannot do this task inside a budget worth spending."
    ),
    "qwen3.8-27b": (
        "The same, twice: sixteen thousand completion tokens, finish_reason 'length', no "
        "readable answer."
    ),
    "kimi-k3.1-pro": (
        "Four timeouts at six hundred seconds each on the first run and nothing else -- forty "
        "of that run's fifty-five minutes. A sibling, kimi-k3, was asked once at three hundred "
        "seconds and did not answer either before the probe was stopped."
    ),
    "the Azure resource's other models": (
        "Not asked. The investigator authorised gpt-6-astra on that resource, and its "
        "catalogue listing is what Azure offers rather than what is deployed; asking "
        "models nobody authorised is not a family count worth having."
    ),
}

#: e-INFRA rate-limits per API key and this is the investigator's own quota. Six
#: concurrent requests drew 429 on a third of calls; two is what `models.yaml`
#: declares and what this obeys.
CONCURRENCY = 2
RETRIES = 3
BACKOFF_S = 5.0

#: Five minutes, and one retry rather than three. The first run gave
#: `kimi-k3.1-pro` four attempts at ten minutes each and got a timeout every
#: time: forty minutes of the fifty-five produced nothing. A model that cannot
#: answer twice in five minutes is recorded as unavailable, which is a fact
#: about the endpoint and not a failure of the method.
TIMEOUT_S = 300
TIMEOUT_ATTEMPTS = 2

#: What a reasoning model gets, and what it gets on a second ask. `glm-5.3-flash`
#: and `qwen3.8-27b` each spent all sixteen thousand tokens thinking and returned
#: nothing: `finish_reason` was `length`, which this project's rule says decides
#: `ok` precisely so the caller can escalate. The first run marked them ok
#: because the HTTP status was 200, which is the fault that rule exists for.
BUDGET = 16000
ESCALATED_BUDGET = 48000

GOAL = (
    "Group criteria for judging the quality of an AI-written psychotherapy session note into "
    "higher-order properties. Two criteria belong to the same property when they behave the "
    "same way IN USE, which means all of these tend to hold: a rater's answer to one would "
    "predict their answer to the other; a note that fails one would typically also fail the "
    "other; the same places in the session transcript settle both; and one question could "
    "decide both.\n\n"
    "Do NOT group by similar wording. Two criteria can read alike and behave differently: one "
    "asking whether a professional can understand the note and one asking whether the client "
    "can are worded alike, have opposite readers, rest on opposite evidence, and an answer to "
    "one predicts nothing about the other. Equally, two criteria can be worded differently and "
    "behave identically, when the same procedure settles both."
)

_quota = threading.Lock()
_calls = {"n": 0, "prompt_tokens": 0, "completion_tokens": 0, "retries": 0}


def settings(provider: str) -> tuple[str, str]:
    spec = PROVIDERS[provider]
    found: dict[str, str] = {}
    path = REPO / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                found[key.strip()] = value.strip().strip('"').strip("'")
    base = spec["base_url"]
    if spec["base_url_env"]:
        base = os.environ.get(spec["base_url_env"]) or found.get(spec["base_url_env"]) or base
    if not base:
        raise SystemExit(f"{spec['base_url_env']} is not set; it lives outside every tracked file")
    token = os.environ.get(spec["token_env"]) or found.get(spec["token_env"], "")
    if not token:
        raise SystemExit(f"{spec['token_env']} is not set; it lives outside every tracked file")
    return base.rstrip("/"), token


def ask(provider: str, model: str, prompt: str, *, max_tokens: int = BUDGET) -> dict:
    """One prompt, one user turn, retried on 429 and 5xx as the policy says.

    **`finish_reason` decides `ok`, not the HTTP status.** A reasoning model that
    spends its whole budget thinking returns 200 and an empty answer, and the
    first run of this module recorded two families as successes on that basis.
    A truncated answer is a failure on both sides, which is what lets a caller
    escalate the budget rather than publish a blank.

    Returns the text and what it cost, and never raises for a refusal: a model
    that will not answer is a recorded fact about the run, not an exception that
    throws the other eleven away.
    """
    base, token = settings(provider)
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": max_tokens,
        }
    ).encode("utf-8")
    last = ""
    timeouts = 0
    for attempt in range(1, RETRIES + 2):
        request = urllib.request.Request(
            base + "/chat/completions",
            data=body,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:
                payload = json.loads(answer.read())
            choice = (payload.get("choices") or [{}])[0]
            usage = payload.get("usage") or {}
            with _quota:
                _calls["n"] += 1
                _calls["prompt_tokens"] += usage.get("prompt_tokens") or 0
                _calls["completion_tokens"] += usage.get("completion_tokens") or 0
            finish = choice.get("finish_reason")
            text = (choice.get("message") or {}).get("content") or ""
            return {
                # The rule this module broke on its first run: a truncated answer
                # is a failure, whatever the status line said.
                "ok": finish != "length" and bool(text.strip()),
                "truncated": finish == "length",
                "text": text,
                "served_model": payload.get("model"),
                "finish_reason": finish,
                "max_tokens": max_tokens,
                "usage": {k: usage.get(k) for k in ("prompt_tokens", "completion_tokens")},
                "attempts": attempt,
            }
        except urllib.error.HTTPError as error:
            last = f"HTTP {error.code}"
            if error.code not in (408, 425, 429, 500, 502, 503, 504):
                break
        except TimeoutError:
            last = "TimeoutError"
            timeouts += 1
            if timeouts >= TIMEOUT_ATTEMPTS:
                break
        except Exception as error:  # noqa: BLE001 - recorded, not swallowed
            last = f"{type(error).__name__}"
        with _quota:
            _calls["retries"] += 1
        time.sleep(BACKOFF_S * attempt)
    return {"ok": False, "text": "", "error": last, "attempts": attempt, "max_tokens": max_tokens}


def ask_escalating(provider: str, model: str, prompt: str) -> dict:
    """Ask, and ask once more with a larger budget if the answer was truncated.

    This is the escalation the `finish_reason` rule exists to make possible. Two
    of six families returned nothing on the first run having spent every token
    on thinking; recording that as a success and moving on is what this stops.
    """
    answer = ask(provider, model, prompt, max_tokens=BUDGET)
    if not answer.get("truncated"):
        return answer
    again = ask(provider, model, prompt, max_tokens=ESCALATED_BUDGET)
    again["escalated_from"] = BUDGET
    again["first_attempt_truncated"] = True
    return again


def as_json(text: str) -> dict | None:
    """The answer as an object, or nothing.

    Not every model honours a JSON instruction, and a run whose answer cannot be
    read is recorded as that rather than quietly dropped. The fallback takes the
    outermost braces, which is what a model wrapping JSON in prose produces.
    """
    for candidate in (text, *re.findall(r"\{.*\}", text, re.S)):
        try:
            found = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        if isinstance(found, dict):
            return found
    return None


def pool() -> list[dict]:
    """The forty-five criteria a rater sees, in catalog order, English."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    withdrawn = set(json.loads(CZECH.read_text(encoding="utf-8"))["panel_sheet"]["withdrawn"])
    return [
        {"id": c["id"], "label": c["label"], "definition": c["definition"]}
        for c in sorted(catalog["candidates"], key=lambda c: c["id"])
        if c["id"] not in withdrawn
    ]


def propose_prompt(items: list[dict]) -> str:
    lines = [f"- {item['label']}: {item['definition']}" for item in items]
    return (
        f"{GOAL}\n\nHere are {len(items)} criteria, in no meaningful order:\n\n"
        + "\n".join(lines)
        + "\n\nPropose between 5 and 10 higher-order properties. For each give: a short English "
        "name, a short Czech name, and one sentence in English saying what makes a criterion "
        "belong to it -- phrased in terms of use, not of wording. Do not assign the criteria "
        "yet and do not list them. Answer as JSON and nothing else: "
        '{"properties": [{"name_en": ..., "name_cs": ..., "belongs_when_en": ...}]}'
    )


def assign_prompt(items: list[dict], properties: list[dict]) -> str:
    named = "\n".join(
        f"- {p['name_en']}: {p.get('belongs_when_en', '')}" for p in properties
    )
    lines = [f"- {item['label']}: {item['definition']}" for item in items]
    return (
        f"{GOAL}\n\nThese are the higher-order properties:\n\n{named}\n\n"
        f"These are the {len(items)} criteria:\n\n" + "\n".join(lines) + "\n\n"
        "For every criterion, say which property's procedure would settle it. Use the "
        "criterion's name exactly as written above and the property's English name exactly as "
        "written above.\n\n"
        "Three answers are allowed and you should use whichever is true:\n"
        '- one property name, when exactly one procedure settles it;\n'
        '- the string "none", when no listed property\'s procedure settles it;\n'
        "- a list of two or more property names, when the criterion genuinely runs through "
        "them and no single procedure settles it.\n\n"
        "Do not force a criterion into a property whose procedure does not settle it. A "
        'forced assignment and a truthful "none" are not equally good answers: the second is '
        "a finding and the first is noise.\n\n"
        'Answer as JSON and nothing else: {"of": {"<criterion name>": "<property name_en>" '
        'or "none" or ["<name>", "<name>"]}}'
    )


def one_run(provider: str, model: str, seed: int, items: list[dict]) -> dict:
    order = list(items)
    random.Random(seed).shuffle(order)
    record: dict = {
        "provider": provider,
        "model": model,
        "order_seed": seed,
        "criteria": len(order),
        "order": [item["id"] for item in order],
    }

    proposed = ask_escalating(provider, model, propose_prompt(order))
    record["propose"] = {k: v for k, v in proposed.items() if k != "text"}
    # The raw answers are kept. The first parser lost four criteria a run to a
    # shortened label, and fixing it meant asking every model again because
    # nothing had written down what they said.
    record["raw_propose"] = proposed.get("text", "")[:20000]
    found = as_json(proposed["text"]) if proposed["ok"] else None
    properties = (found or {}).get("properties") or []
    properties = [
        p
        for p in properties
        if isinstance(p, dict) and p.get("name_en") and p.get("name_cs")
    ]
    if not properties:
        record["failed"] = "the proposer returned no readable properties"
        return record
    record["properties"] = properties

    assigned = ask_escalating(provider, model, assign_prompt(order, properties))
    record["assign"] = {k: v for k, v in assigned.items() if k != "text"}
    record["raw_assign"] = assigned.get("text", "")[:20000]
    answer = (as_json(assigned["text"]) or {}).get("of") if assigned["ok"] else None
    if not isinstance(answer, dict):
        record["failed"] = "the assigner returned no readable assignment"
        return record

    # Three ways to resolve the criterion a row names, and the third is why the
    # first attempt lost exactly four. Every model shortened the four labels that
    # contain a colon -- "Economy: every sentence serves something" came back as
    # "Economy" -- so the row was unreadable and the criterion unplaced. All
    # forty-five pre-colon prefixes are distinct and none equals another label in
    # full, checked on 2026-11-05, so taking the prefix resolves a name rather
    # than guessing one. Case folding is the same kind of normalisation. Nothing
    # fuzzier: a near-miss resolved by similarity would be an assignment this
    # code invented.
    by_label = {item["label"]: item["id"] for item in order}
    folded = {item["label"].casefold(): item["id"] for item in order}
    prefixed = {item["label"].split(":")[0].strip().casefold(): item["id"] for item in order}
    names = {p["name_en"] for p in properties}
    folded_names = {p["name_en"].casefold(): p["name_en"] for p in properties}

    def resolve(label: str) -> str | None:
        text = str(label).strip()
        return by_label.get(text) or folded.get(text.casefold()) or prefixed.get(
            text.split(":")[0].strip().casefold()
        )

    def read(rows: dict) -> tuple[dict, dict, dict, list, list]:
        """One property, none of them, or several: three answers, kept apart.

        The first version of this prompt demanded exactly one property for every
        criterion. `gpt-6-astra` refused it on one input order and said why --
        no listed property's procedure settles redundancy, economy or a
        truncated note, and forcing them would break the instruction to group by
        how a judgment is settled. It was right, and the catalog agrees with it:
        K08 `Runs through K01, K05, K06` and K21 `Encompasses K05, K10, K12` are
        cross-cutting in the catalog's own prose. So a criterion may now come
        back under one property, under none, or under several, and the three are
        recorded separately rather than flattened into a partition.
        """
        placed: dict[str, str] = {}
        none_of_them: dict[str, bool] = {}
        across: dict[str, list[str]] = {}
        unknown: list[list[str]] = []
        twice: list[list[str]] = []
        for label, prop in rows.items():
            code = resolve(label)
            if code is None:
                unknown.append([str(label)[:80], str(prop)[:120]])
                continue
            if isinstance(prop, str) and prop.strip().casefold() in ("none", "null", ""):
                none_of_them[code] = True
                continue
            wanted = prop if isinstance(prop, list) else [prop]
            found = [folded_names.get(str(p).strip().casefold()) for p in wanted]
            if any(name is None for name in found):
                unknown.append([str(label)[:80], str(prop)[:120]])
                continue
            if len(found) > 1:
                across[code] = sorted(set(found))
                continue
            name = found[0]
            if code in placed and placed[code] != name:
                # The same criterion under two properties in two separate rows.
                # Picking one would be this code deciding what the model did not.
                twice.append([code, placed[code], name])
                continue
            placed[code] = name
        for code, _first, _second in twice:
            placed.pop(code, None)
        return placed, none_of_them, across, unknown, twice

    placed, none_of_them, across, unknown, twice = read(answer)
    record["assigned_to_two_properties"] = twice
    record["no_property_settles_it"] = sorted(none_of_them)
    record["runs_across_properties"] = across
    wanted = {item["id"] for item in order}
    answered = set(placed) | set(none_of_them) | set(across)
    record["missing_first_time"] = sorted(wanted - answered)

    # The re-ask the docstring promised and the first run did not do. Four
    # criteria went missing from one family's answer and six from another's,
    # which left two runs short of the pool and comparable to nothing.
    if record["missing_first_time"]:
        left = [item for item in order if item["id"] not in answered]
        again = ask_escalating(provider, model, assign_prompt(left, properties))
        record["reask"] = {k: v for k, v in again.items() if k != "text"}
        record["raw_reask"] = again.get("text", "")[:20000]
        rows = (as_json(again["text"]) or {}).get("of") if again["ok"] else None
        if isinstance(rows, dict):
            more, more_none, more_across, missed, twice_again = read(rows)
            placed.update(more)
            none_of_them.update(more_none)
            across.update(more_across)
            unknown.extend(missed)
            record["assigned_to_two_properties"] = twice + twice_again
            record["no_property_settles_it"] = sorted(none_of_them)
            record["runs_across_properties"] = across

    record["unreadable_rows"] = unknown
    # Said nothing about, which is not the same as placed under nothing: the
    # second is an answer and this is silence.
    record["missing"] = sorted(
        wanted - (set(placed) | set(none_of_them) | set(across))
    )
    record["of"] = placed
    record["placed_under_one"] = len(placed)
    record["clusters"] = len(set(placed.values()))
    record["unused_properties"] = sorted(names - set(placed.values()))
    return record


def main() -> int:
    items = pool()
    jobs = [
        (provider, model, seed) for provider, model, seeds in MODELS for seed in seeds
    ]
    print(
        f"{len(items)} criteria | {len(MODELS)} families that answer | {len(jobs)} runs | "
        f"{len(COULD_NOT_ANSWER)} recorded as unable"
    )
    if "--write" not in sys.argv:
        print("dry run; pass --write to ask the models")
        return 0

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool_of:
        runs = list(pool_of.map(lambda job: one_run(job[0], job[1], job[2], items), jobs))

    ok = [r for r in runs if not r.get("failed") and not r.get("missing")]
    payload = {
        # Not AUTHORED-INSTRUMENT-TEXT: the Czech in here is a model's, and the
        # markers in this repository say who wrote a string. Nothing from this
        # file reaches a rater until the Czech has been written and read back.
        "marker": "MODEL-DRAFTED-INSTRUMENT-TEXT",
        "what_this_is": (
            "Independent clusterings of the criteria by how they behave in use, one per "
            "family per input order. Proposer and assigner after GoalEx and TnT-LLM; see "
            "research/gen2/cluster_pragmatic.py for the goal and why the assignment is one "
            "call rather than forty-five."
        ),
        "what_it_is_not": (
            "Not semantic similarity, which is research/gen2/clustering/semantic.json, and "
            "not yet a cluster column for a rater's sheet: the Czech names here are drafts a "
            "model wrote, and Czech that leaves this project is written and read back."
        ),
        "built_on": "2026-11-05",
        "goal_given_to_every_model": GOAL,
        "criteria": [item["id"] for item in items],
        "families_that_answer": [f"{p}:{m}" for p, m, _ in MODELS],
        "could_not_answer": COULD_NOT_ANSWER,
        "why_astra_gets_more_orders": (
            "It is served from Azure and not from e-INFRA, so its calls do not come out of the "
            "investigator's e-INFRA quota. Order-sensitivity is therefore measured on it, and "
            "the two e-INFRA families carry the cross-family comparison at two orders each."
        ),
        "concurrency": CONCURRENCY,
        "quota": dict(_calls),
        "wall_clock_s": round(time.monotonic() - started, 1),
        "runs_attempted": len(runs),
        "runs_usable": len(ok),
        "runs": runs,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "pragmatic-runs.json"
    out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {out.relative_to(REPO).as_posix()}")
    for run in runs:
        if run.get("failed"):
            print(f"  {run['model']:22} seed {run['order_seed']}  FAILED: {run['failed']}")
        else:
            print(
                f"  {run['model']:22} seed {run['order_seed']}  "
                f"{run['clusters']:2} clusters | one {run['placed_under_one']:2} | "
                f"none {len(run['no_property_settles_it']):2} | "
                f"across {len(run['runs_across_properties']):2} | "
                f"silent {len(run['missing']):2} | "
                f"unreadable {len(run['unreadable_rows'])}"
            )
    print(
        f"calls {_calls['n']} | retries {_calls['retries']} | "
        f"prompt tokens {_calls['prompt_tokens']} | completion {_calls['completion_tokens']} | "
        f"{payload['wall_clock_s']}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

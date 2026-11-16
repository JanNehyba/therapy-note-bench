"""The audit must find a planted defect, not merely report zero.

An independent review of the self-audit on 2026-10-22 made one finding that
mattered more than the others: *"The gate enforces the checker's answer, not its
detection ability."* It proved it by replacing one pattern with a never-matching
one, which took the live count from one to zero; regenerating the saved report
then satisfied the only test that looked. Narrowing a check was indistinguishable
from repairing the data.

Every test here hands the checker an input with a defect in it and requires the
defect to come back. Each one is an input the review constructed and the checker
of that day passed:

    a governing version followed by a colon        operational.json said 2.3.0
    a Czech label that is only a quotation         the exemption stripped it away
    the adjective form of "measured"               the filter buttons used it
    a dated count beside a current one            the exemption covered the line
    a generation-2 row in the ledger              the claim and the totals both lied

And each has its opposite beside it: the historical sentence that must stay
spared, the sentence that explains the old label by quoting it, the repaired
label. A check that catches everything is as useless as one that catches
nothing, and both halves have to hold at once.

This file carries no Czech of its own. The Czech it needs is built from code
points, so that the file checking for Czech does not need an exception for it.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
GEN2 = REPO / "research" / "gen2"

#: Built rather than written, so this file holds no Czech. "MERI SE", "Jen
#: merene", "Jen nemerene", "NAVRZENO K MERENI" and the quotation marks.
E, R, I_, EE, ZZ = chr(0x11A), chr(0x158), chr(0xCD), chr(0x11B), chr(0x17D)
R_ = chr(0x159)
LOW_E, LOW_I = chr(0x11B), chr(0xED)
OPEN_Q, CLOSE_Q = chr(0x201E), chr(0x201C)
MERI_SE = f"M{E}{R}{I_} SE"
JEN_MERENE = f"Jen m{LOW_E}{R_}en{chr(0xE9)}"
JEN_NEMERENE = f"Jen nem{LOW_E}{R_}en{chr(0xE9)}"
NAVRZENO = f"NAVR{ZZ}ENO K M{E}{R}EN{I_}"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(f"gen2_{name}", GEN2 / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"gen2_{name}"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def audit():
    return _module("audit")


@pytest.fixture(scope="module")
def state():
    return _module("state")


# --- C1, which is a registry because no pattern could do it ------------------


def test_a_registered_pool_count_is_checked_against_the_list(audit, monkeypatch):
    """A registered phrase whose number is wrong must come back as a finding.

    Four patterns were tried before this became a registry, and the last one
    failed because "38 candidates rest on at least one source property" is a
    correct statement about a part of the pool and reads exactly like a stale
    statement about its size.
    """
    monkeypatch.setattr(
        audit, "POOL_CLAIMS", (("research/gen2/catalog/catalog.json", "{n} candidates in a row"),)
    )
    found = audit.c1_pool([])
    assert len(found) == 1
    assert found[0]["holds"] == len(audit.load("research/gen2/catalog/catalog.json")["candidates"])


def test_the_registry_names_phrases_that_are_actually_published(audit):
    """An entry nobody publishes any more detects nothing and must be removed.

    This is the sensitivity test for a registry: it cannot be weakened by
    tightening a pattern, only by deleting an entry, so what has to be checked is
    that every entry still points at a sentence that exists.
    """
    assert audit.POOL_CLAIMS, "an empty registry detects no pool count at all"
    truth = len(audit.load("research/gen2/catalog/catalog.json")["candidates"])
    for name, template in audit.POOL_CLAIMS:
        assert template.format(n=truth) in audit.text_of(name), (
            f"{name} no longer publishes {template!r}; the entry detects nothing"
        )


def test_what_the_wide_net_catches_is_reported_and_not_counted(audit):
    """Kept so that tightening the registry cannot make anything invisible."""
    report = audit.run()
    assert report["counts"]["to_triage"] == len(report["to_triage"])
    assert report["to_triage_note"].strip()
    for row in report["to_triage"]:
        assert set(row) == {"path", "says", "line"}


# --- C2, the version presented as governing ----------------------------------


def test_a_governing_version_followed_by_a_colon_is_found(audit):
    """The case the narrowed lookahead rejected, and the defect it hid."""
    line = "Feasibility pilot under research protocol 2.3.0: the two public AnnoMI"
    assert audit.VERSION.search(line), "a colon introduces a governing scope"


@pytest.mark.parametrize(
    "line",
    [
        "repaired on 2026-09-15 by commit 4da6055. Protocol 2.1.0 lists the",
        "Arrived after protocol 2.7.0 froze the round's measured set at 16",
        "bounded by decision D6 in protocol 2.1.0.",
    ],
)
def test_a_historical_version_reference_is_not_a_finding(audit, line):
    """Thirteen true sentences about the past were reported as faults once."""
    assert not audit.VERSION.search(line)


def test_a_stale_date_beside_the_governing_version_is_found(audit, monkeypatch):
    """The defect that got past C2 because the version string was right.

    On 2026-11-05 a patch replaced `2.30.0, amended` with `2.31.0, amended` and
    left the date on the next line at 2026-11-02. C2 compared versions, the
    version was now correct, and the page kept a wrong date for three days.
    """
    live = audit.load("research/gen2/protocol.json")["version"]
    planted = f"Research protocol: {live}, amended\non 2026-11-02 before any pilot run;"
    monkeypatch.setattr(audit, "text_of", lambda path: planted)
    found = [f for f in audit.c2_version(["docs/gen2.md"]) if f["check"] == "C2 amendment date"]
    assert len(found) == 1
    assert found[0]["says"] == "2026-11-02"
    assert (
        found[0]["holds"]
        == audit.load("research/gen2/protocol.json")["decision_ledger"][-1]["date"]
    )


def test_a_date_beside_an_older_version_is_not_a_finding(audit, monkeypatch):
    """Because "amended on" in a sentence about the past is a true sentence."""
    monkeypatch.setattr(
        audit, "text_of", lambda path: "protocol 2.1.0, amended on 2026-09-15, lists the"
    )
    assert not [
        f for f in audit.c2_version(["docs/anything.md"]) if f["check"] == "C2 amendment date"
    ]


def test_a_stale_retained_range_is_found(audit, monkeypatch):
    """The other half of the same sentence, wrong for two amendments."""
    monkeypatch.setattr(audit, "text_of", lambda path: "2.28.0 to 1.0.0 are retained in history.")
    found = [f for f in audit.c2_version(["docs/gen2.md"]) if f["check"] == "C2 retained versions"]
    assert len(found) == 1
    assert found[0]["says"] == "2.28.0 to 1.0.0"
    protocol = audit.load("research/gen2/protocol.json")
    assert found[0]["holds"].startswith(protocol["supersedes"] + " to ")


# --- C9, a figure a record states and an artefact derives --------------------


def test_a_registered_figure_is_checked_against_the_artefact(audit, monkeypatch):
    """The sentence as it actually stood on 2026-11-08, planted back.

    Two of its four figures were real -- 0.28 is a criterion's distance to its
    closest group and 0.71 a group's cohesion -- and two were not: 0.24 was the
    same distance measured against a grouping that no longer exists, and 0.38
    was a counterfactual typed in from a session, which recomputes to 0.49.
    """
    real = audit.load
    # The group's name comes from the artefact for the same reason the registry
    # reads it there: it is Czech, and this file may not carry Czech text.
    # The planted figures have to be wrong ones, and the pair this test used
    # until 2026-11-16 -- 0.24 to 0.28 beside 0.71 to 0.38 -- became the truth
    # when the regrouping moved what the groups hold. A test that plants the
    # right answer asserts nothing, so these are figures no artefact derives.
    planted = (
        "Nine independent clusterings. Six of the eight hold when the question is changed, "
        "and their closest group is at 0.11 to 0.19. `"
        + audit._gaining_group("K23")
        + "` would fall from 0.90 to 0.95."
    )

    def fake(path):
        if path == audit.CZECH:
            whole = dict(real(path))
            grouping = dict(whole["groupings_pragmatic"])
            grouping["note"] = planted
            whole["groupings_pragmatic"] = grouping
            return whole
        return real(path)

    monkeypatch.setattr(audit, "load", fake)
    found = {f["holds"]: f["says"] for f in audit.c9_record_figures()}
    assert found.pop(audit._closest_range()) == "0.11 to 0.19"
    rehomed = audit._rehomed(audit._gaining_group("K23"))
    assert found.pop(rehomed) == "0.90 to 0.95"
    assert not found, f"nothing else should have moved: {found}"


def test_the_registry_names_sentences_that_are_actually_published(audit):
    """Which is the same property as the audit reporting nothing live.

    Asserted on the registry as well, because a check whose registry has gone
    empty also reports nothing live, and the two look identical from outside.
    """
    assert len(audit.RECORD_FIGURES) >= 8
    for path, reader, sentence, deriver in audit.RECORD_FIGURES:
        template = sentence() if callable(sentence) else sentence
        assert "{n}" in template, template
        text = " ".join(reader().split())
        assert template.format(n=deriver()) in text, (path, template)


def test_a_pair_share_is_checked_as_the_percentage_the_record_writes(audit, monkeypatch):
    """The record states three pair shares as percentages, and 75% is 6 of 8.

    The first version of this check compared decimals only, so the three
    sentences the record writes this way were the ones it could not read.
    """
    real = audit.load

    def fake(path):
        if path == audit.CZECH:
            whole = dict(real(path))
            grouping = dict(whole["groupings_pragmatic"])
            # K36's reason moved into `rejoined` on 2026-11-16, when the
            # investigator put the four the audit had removed back into their
            # groups. The registered sentence moved with it.
            rejoined = dict(grouping["rejoined"])
            criteria = {code: dict(row) for code, row in rejoined["criteria"].items()}
            key = "the_audit_s_reason_for_taking_it_out"
            criteria["K36"][key] = criteria["K36"][key].replace("in 75% of runs", "in 70% of runs")
            rejoined["criteria"] = criteria
            grouping["rejoined"] = rejoined
            whole["groupings_pragmatic"] = grouping
            return whole
        return real(path)

    monkeypatch.setattr(audit, "load", fake)
    found = audit.c9_record_figures()
    assert [(f["says"], f["holds"]) for f in found] == [("70%", "75%")]
    assert found[0]["holder"] == audit.FINAL


def test_a_sentence_that_stops_being_published_is_a_finding(audit, monkeypatch):
    """A registry entry is a claim that the record still says this.

    `c1_pool` learned this: a template nobody publishes any more means the
    registry is describing a sentence that is gone, which is a defect in the
    registry and has to be visible rather than silently passing.
    """
    real = audit.load

    def fake(path):
        if path == audit.CZECH:
            whole = dict(real(path))
            grouping = dict(whole["groupings_pragmatic"])
            grouping["note"] = "nothing about clusterings at all"
            whole["groupings_pragmatic"] = grouping
            return whole
        return real(path)

    monkeypatch.setattr(audit, "load", fake)
    says = {f["says"] for f in audit.c9_record_figures()}
    assert says == {"the sentence is not published"}


# --- C6, the Czech word that asserted a measurement --------------------------


def test_a_label_that_is_only_a_quotation_is_found(audit):
    """The exemption stripped the whole label away and what was left matched nothing."""
    label = f"{OPEN_Q}{MERI_SE}{CLOSE_Q}"
    assert audit.MEASURES.search(audit.without_quotations(label))


def test_a_sentence_that_explains_the_old_label_is_not_a_finding(audit):
    """Why the exemption exists: the page says what the rows used to read."""
    explains = (
        f"Do 21. 10. 2026 st{chr(0xE1)}lo u tmav{chr(0xFD)}ch {R_}{chr(0xE1)}dk"
        f"{chr(0x16F)} {OPEN_Q}m{LOW_E}{R_}{LOW_I} se{CLOSE_Q}, anglicky jinak."
    )
    assert not audit.MEASURES.search(audit.without_quotations(explains))


def test_the_adjective_form_is_found(audit):
    """The filter buttons partitioned the criteria into measured and unmeasured."""
    assert audit.MEASURES.search(JEN_MERENE)


@pytest.mark.parametrize("spared", [NAVRZENO, JEN_NEMERENE])
def test_the_repaired_and_the_negated_forms_are_not_findings(audit, spared):
    """A pattern that reported the repair as the defect would be worse than none."""
    assert not audit.MEASURES.search(spared)


# --- the exemptions that are left, and the one that is not ------------------


def test_there_is_no_sentence_level_exemption(audit):
    """It existed for one sentence, acquired two loopholes, and is gone.

    It exempted a value whose sentence dated it, for the panel's registration
    saying the pool was 34 items on the day the rule was registered. The review
    found both of its holes: it covered the whole line, so a current claim beside
    a dated one went quiet too, and it was evaluated against a truncated copy of
    the line, so whether it fired depended on how long the surrounding field name
    was -- which is what made the committed zero go stale.

    It is unreachable now in any case: C1 is a registry, and its wide net stopped
    counting "items" as a word that means a candidate, so that sentence matches
    nothing. A dead exemption reads as a safeguard and is only a surface, so this
    asserts it stays gone.
    """
    assert not hasattr(audit, "dated_sentence")
    assert not hasattr(audit, "DATED_SENTENCES")
    assert "dated_sentence" not in (GEN2 / "audit.py").read_text(encoding="utf-8")


def test_a_record_level_exemption_says_which_record_and_why(audit):
    """What is left: a whole file, named, with a reason, and nothing wider."""
    assert audit.DATED_RECORDS
    for path, why in audit.DATED_RECORDS.items():
        assert (REPO / path).exists(), f"{path} is exempt and is not there"
        assert len(why.split()) >= 5, f"{path} is exempt for {why!r}"


# --- the state file ---------------------------------------------------------


def test_a_generation_two_row_flips_the_claim_and_stays_out_of_generation_one(state):
    """Handed one, the builder said measured and "no note has been written" at once."""
    planted = [
        {"track": "tneval-soap", "prompt_version": "tneval-soap-v1", "judge_model": "j1"},
        {"track": "gen2-continuity", "prompt_version": "gen2-profiles-v1", "judge_model": "j2"},
    ]
    report = state.generations(planted)
    two = report["generation_2"]
    assert two["measured"] is True and two["rows"] == 1
    assert "has rows in the result ledger" in two["what_that_means"]
    assert "no note has been written" not in two["what_that_means"].lower()

    one = report["generation_1"]
    assert one["rows"] == 1
    assert "gen2-continuity" not in one["tracks"]
    assert "gen2-profiles-v1" not in one["prompt_versions"]
    assert one["judges"] == ["j1"]


def test_with_no_generation_two_row_it_says_what_it_cannot_see(state):
    """The ledger's silence is evidence about the ledger, not about the notes."""
    report = state.generations(
        [{"track": "icare", "prompt_version": "icare-zeroshot-v1", "judge_model": "j"}]
    )
    two = report["generation_2"]
    assert two["measured"] is False
    assert "pipeline.py" in two["what_this_does_not_establish"]
    assert "gitignored" in two["what_this_does_not_establish"]


# --- C8, the served purposes the ledger and the field disagreed about --------


def test_a_purpose_the_planner_serves_and_the_panel_never_rates_is_found(audit, monkeypatch):
    """The defect that stood for a day: D22 said audit leaves, the field kept it.

    The investigator found it by asking why the code still holds four profiles
    after several audits. C5 resolves a dotted path a decision names and D22
    names its targets in sentences, so nothing compared the field the planner
    reads with the tabs the panel answers on.
    """
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.SERVED_PURPOSES:
            value["pilot"]["purposes"] = ["continuity", "audit"]
            value["pilot"]["purposes_out_of_scope"] = [
                e for e in value["pilot"]["purposes_out_of_scope"] if e["purpose"] != "audit"
            ]
        if path == audit.CATALOG_PURPOSES:
            # The catalog is planted to agree, so what is left is the one
            # comparison this test is about.
            value["purposes_in_scope"]["served"] = ["continuity", "audit"]
            value["purposes_in_scope"]["out_of_scope"] = ["supervision", "client"]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c8_served_purposes()
    assert [f["says"] for f in found] == ["audit"]
    assert found[0]["holds"] == "no tab asks about it"


def test_a_tab_the_planner_cannot_generate_for_is_found(audit, monkeypatch):
    """The other direction, which is the failure mode of the repair itself.

    Dropping a purpose from the field to silence the first finding would leave
    the panel rating a note type nothing can be generated for, so the check has
    to fire both ways or the repair is a way of hiding the defect.
    """
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.SERVED_PURPOSES:
            value["pilot"]["purposes"] = []
            value["pilot"]["purposes_out_of_scope"] = [
                {"purpose": p, "reason": "planted", "decision": "D0"}
                for p in ("supervision", "client", "audit", "continuity")
            ]
        if path == audit.CATALOG_PURPOSES:
            value["purposes_in_scope"]["served"] = []
            value["purposes_in_scope"]["out_of_scope"] = [
                "supervision",
                "client",
                "audit",
                "continuity",
            ]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c8_served_purposes()
    assert [f["says"] for f in found] == ["continuity"]
    assert found[0]["holds"] == "not served"


def test_the_served_purposes_check_reads_two_files_that_both_say_a_scope(audit):
    """The sensitivity test: a check pointed at nothing detects nothing.

    Narrowing this check means pointing it at a file or a field that is not
    there, which raises rather than returning a quiet zero, or emptying the
    sheet's purposes, which this requires to be populated.
    """
    protocol = audit.load(audit.SERVED_PURPOSES)
    assert protocol["pilot"]["purposes"], "a round that serves nothing detects nothing"
    purposes = audit.load(audit.SHEET_PURPOSES)["panel_sheet"]["purposes"]
    assert purposes, "a sheet with no tabs detects nothing"
    assert any(entry["maps_to_code"] for entry in purposes.values()), (
        "no tab names a profile, so the comparison has nothing to compare"
    )
    assert audit.c8_served_purposes() == [], "the repaired protocol has no finding left"


def test_the_catalogs_second_statement_of_the_scope_is_compared(audit, monkeypatch):
    """The third file, found the same way: by the investigator asking.

    catalog.json states the round's scope in purposes_in_scope, and every
    published view of the scope is built from it. It held ["continuity",
    "audit"] under D8 on the day the protocol stopped holding them, so the
    repair that fixed the protocol alone would have left the catalog saying the
    old thing and the audit reporting zero.
    """
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.CATALOG_PURPOSES:
            value["purposes_in_scope"]["served"] = ["continuity", "audit"]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c8_served_purposes()
    assert len(found) == 1
    assert found[0]["says"] == ["audit", "continuity"]
    assert found[0]["holds"] == ["continuity"]
    assert "second time" in found[0]["note"]


def test_the_catalog_dropping_a_purpose_from_its_record_is_compared(audit, monkeypatch):
    """Agreeing on what is served is not agreeing on the scope.

    A catalog that serves the same purpose and forgets which ones were dropped
    answers the question differently, and a check that compared only `served`
    would call that agreement.
    """
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.CATALOG_PURPOSES:
            value["purposes_in_scope"]["out_of_scope"] = ["supervision", "client"]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c8_served_purposes()
    assert [f["says"] for f in found] == [["client", "supervision"]]
    assert found[0]["holds"] == ["audit", "client", "supervision"]


def test_an_item_the_catalog_settled_is_not_left_open(audit, monkeypatch):
    """The open list as it actually stood, planted back.

    Both items were closed hours after the record was written, and the sentence
    that called them open stood for thirteen days. What makes them checkable is
    that the catalog settles each one in a field: K13's definition records the
    naming of its reader, and `tensions_policy` exists or it does not.
    """
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.RATER_COMMENTS:
            value["open_items"] = ["K13", "the tension field", "K32"]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c10_rater_comments()
    assert [f["says"] for f in found] == ["K13 is open", "the tension field is open"]
    assert {f["holds"] for f in found} == {"it is decided"}
    # K32 is open and must not be reported: its test has not been run.
    assert not any("K32" in f["says"] for f in found)


def test_an_item_the_catalog_has_not_settled_stays_open(audit):
    """The other half. The record as it stands reports nothing."""
    assert audit.c10_rater_comments() == []


def test_a_note_against_a_candidate_the_catalog_lacks_is_found(audit, monkeypatch):
    """A code renamed in the catalog and not in the notes unjoins the two."""
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.CATALOG:
            value["candidates"] = [c for c in value["candidates"] if c["id"] != "K32"]
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c10_rater_comments()
    assert [f["says"] for f in found] == ["K32"]
    assert found[0]["holds"] == "absent"


def test_the_count_of_his_notes_counts_the_list(audit, monkeypatch):
    """The C3 shape, on a record that states its own length."""
    real = audit.load

    def planted(path: str):
        value = real(path)
        if path == audit.RATER_COMMENTS:
            value["counts"] = dict(value["counts"], comments=6)
        return value

    monkeypatch.setattr(audit, "load", planted)
    found = audit.c10_rater_comments()
    assert [f["says"] for f in found] == [6]
    assert found[0]["holds"] == 7

"""The Gen-2 notice on the leaderboard: a link to something that exists.

The index page says that a second generation is in preparation and links to
its candidate catalog. Nothing visible goes on `index.html` without a committed
artefact and a test binding it, so this holds the notice to five things: the
catalog page it links to is published beside it, the two repository files it
names are tracked, the notice claims no number and no result, what it says
about who has looked at the catalog is what the records say, and it does not
call the retention rule registered while nothing is.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from tnb import report

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = report.TEMPLATE_DIR / "leaderboard.html"
INDEX = REPO / "docs" / "index.html"


def _notice(text: str) -> str:
    match = re.search(r'<p class="methods-link" id="gen2-notice">.*?</p>', text, re.S)
    assert match, "the Gen-2 notice is not on the page"
    return match.group(0)


def _links(notice: str) -> list[str]:
    return re.findall(r'href="([^"]+)"', notice)


def test_the_notice_links_to_the_catalog_page_and_to_tracked_files():
    notice = _notice(TEMPLATE.read_text(encoding="utf-8"))
    links = _links(notice)
    assert links[0] == "gen2-catalog.html"
    assert (REPO / "docs" / "gen2-catalog.html").is_file(), "the notice links to no page"
    prefix = "https://github.com/JanNehyba/therapy-note-bench/blob/main/"
    for link in links[1:]:
        assert link.startswith(prefix)
        assert (REPO / link.removeprefix(prefix)).is_file(), f"{link} names a missing file"
    assert {link.removeprefix(prefix) for link in links[1:]} == {
        "docs/gen2.md",
        "research/gen2/protocol.json",
    }


def test_the_notice_says_what_gen2_is_not():
    notice = _notice(TEMPLATE.read_text(encoding="utf-8"))
    # Whitespace collapsed, because the notice is wrapped prose and a phrase that
    # straddles a line break is the same sentence to a reader. Rewording it once
    # pushed `nothing from it is scored` over a newline and failed a check that
    # had nothing to say about where the lines end.
    flat = " ".join(re.sub(r"<[^>]+>", " ", notice).split())
    assert "in preparation" in flat
    assert "AI-authored" in flat
    assert "No independent panel has rated" in flat
    assert "nothing from it is scored" in flat
    # A figure typed into the template would be a claim nothing checks.
    assert not re.search(r"(?<![\w-])\d", re.sub(r"Gen-2|Generation 2", "", flat))


def test_the_protocol_does_not_call_itself_registered_while_it_is_not():
    """Two keys of one file said the opposite of each other for nineteen days.

    `registration.status` has read not_registered for as long as the block has
    existed. `content_validity.status` opened with "registered before any rating
    exists" from 2026-10-14 until 2026-11-02, and that is the sentence state.json
    quotes as the whole answer about the panel, so the file built to be the one
    place that says what has been run said the panel was registered somewhere.
    Nothing failed: each key was read by different code and no test compared
    them. The investigator read the word in a report and refused it.

    The order of events is still worth something -- a rule written before the
    answers cannot have been chosen after seeing them -- and it is worth nothing
    to a reader who has only our word for the date. The protocol says that
    itself, two keys from where it was being contradicted.

    An actual registration must change this test, which is the point of pinning
    it: the sentence and the block have to move together or neither moves.
    """
    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    registration = protocol["registration"]
    status = protocol["content_validity"]["status"]
    assert registration["status"] == "not_registered"
    assert registration["local_timestamp_is_registration"] is False
    assert not re.match(r"\s*registered", status), "nothing is registered anywhere"
    assert "not registered" in status, "and the quoted sentence says so first"

    # state.json carries both now, so one of them cannot be quoted alone.
    state = json.loads((REPO / "research/gen2/state.json").read_text(encoding="utf-8"))
    assert state["panel"]["external_registration"] == registration
    assert state["panel"]["registration_status_as_the_protocol_states_it"] == status


def test_the_notice_does_not_call_the_rule_registered_while_nothing_is():
    """The word the investigator refused, surviving where he would read it.

    `test_the_protocol_does_not_call_itself_registered_while_it_is_not` holds
    the protocol's two keys against each other. Nothing held the notice, whose
    other test checks four phrases and bans digits, so "was registered before
    any answer existed" stayed on the published page after the protocol had
    stopped saying it. The protocol's own definition is why it matters: a dated
    file in a repository we control is not a registration, and the notice is a
    short summary with no such definition beside it.

    An actual registration must change this test, as it must change the other:
    the page and the block move together or neither moves.
    """
    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    assert protocol["registration"]["status"] == "not_registered", (
        "this test is about that case; a registration rewrites the sentence it guards"
    )

    flat = " ".join(re.sub(r"<[^>]+>", " ", _notice(TEMPLATE.read_text(encoding="utf-8"))).split())
    claimed = re.search(r"\b(?:was|is|been|are|were)\s+(?:pre-?)?registered\b", flat)
    assert not claimed, f"the notice claims a registration this project does not have: {flat}"
    assert "fixed in writing before any answer existed" in flat, (
        "the order of events is worth saying and the notice no longer says it"
    )
    assert "not registered anywhere" in flat, (
        "and it has to say what that is not, in the protocol's own words"
    )


def test_what_the_notice_says_about_people_matches_the_record():
    """Two claims about people, both read from the files that hold them.

    The notice used to say the catalog had no human acceptance at all. That stopped
    being true when the investigator went through it and accepted entries, which is
    the kind of sentence that goes stale silently: nothing on the page depends on
    it, so nothing fails when it turns false. Both halves are checked here instead
    -- that somebody did accept entries, and that the independent panel still has
    not rated any -- because the second is the one a reader would otherwise read
    into the first.

    What the status field has to say changed on 2026-11-02 and the assertion
    changed with it. It read 'no sheet has been sent' while the first rater had
    his workbook open and was writing comments into it: true of the dispatch to
    the panel, false of the file, and state.json quotes this field as the answer
    to which of the two it means. What the notice needs is the rating claim, so
    that is what is pinned here, and a sheet shared for comment no longer
    falsifies it.
    """
    decisions = json.loads((REPO / "research/gen2/decisions.json").read_text(encoding="utf-8"))
    assert decisions["instrument_author"] is True, "the notice names him as the author"
    assert any(d["decision"] == "accept" for d in decisions["decisions"])
    assert decisions["not_adopted"], "the notice says a proposed category was declined"

    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    status = protocol["content_validity"]["status"]
    assert "no rating has been collected" in status, "the notice says no panel has rated"
    assert "not been sent to the panel to be rated" in status, (
        "and the field says which kind of sending it means"
    )
    assert protocol["content_validity"]["retention_rule"]["declared_before_any_answer"] is True


def test_the_published_page_carries_the_same_notice():
    """`tnb report` copies the template; a page rebuilt from an older template
    would announce nothing, and one hand-edited would announce something else."""
    if not INDEX.is_file():
        return
    assert _notice(INDEX.read_text(encoding="utf-8")) == _notice(
        TEMPLATE.read_text(encoding="utf-8")
    )

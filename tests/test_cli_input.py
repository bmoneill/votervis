"""Tests for the interactive prompts and election flow in cli.py."""

import pytest
from rich.console import Console

from votervis import cli
from votervis.candidate import Candidate
from votervis.systems import (
    AMSElection,
    ApprovalElection,
    BordaElection,
    FPTPElection,
    RCVElection,
    STVElection,
    TwoRoundElection,
)

CANDIDATES = ["Alice, Red", "Bob, Blue", "Carol, Green", "done"]
ALICE = Candidate("Alice", "Red")
BOB = Candidate("Bob", "Blue")
CAROL = Candidate("Carol", "Green")


@pytest.fixture
def feed(monkeypatch):
    """Return a function that queues input lines; end of input follows them."""
    lines = []
    eof_count = 0

    def fake_input(*args):
        nonlocal eof_count
        if lines:
            return lines.pop(0)
        eof_count += 1
        assert eof_count < 5, "still prompting after end of input"
        raise EOFError

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(cli.signal, "signal", lambda *args: None)
    monkeypatch.setattr(cli, "console", Console(width=200))
    return lines.extend


@pytest.fixture
def results(monkeypatch):
    """Collect (system, result) pairs instead of displaying them."""
    collected = []
    monkeypatch.setattr(
        cli,
        "display_results",
        lambda result, system: collected.append((system, result)),
    )
    return collected


# ─────────────────────────────────────────────────────────────────────────────
# End of input
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "lines",
    [
        [],
        ["1"],
        ["1", "Alice, Red"],
        ["1", "Alice, Red", "Bob, Blue"],
        ["4", *CANDIDATES],
        ["8", *CANDIDATES],
        ["8", *CANDIDATES, "1"],
        ["8", *CANDIDATES, "1", "1"],
        ["1", *CANDIDATES],
        ["1", *CANDIDATES, "v"],
        ["1", *CANDIDATES, "s"],
        ["1", *CANDIDATES, "v", "1"],
        ["3", *CANDIDATES, "v", "1"],
        ["6", *CANDIDATES, "v", "1"],
        ["8", *CANDIDATES, "1", "1", "done", "done", "done", "v", "1"],
        ["8", *CANDIDATES, "1", "1", "done", "done", "done", "v", "1", "1"],
    ],
)
def test_end_of_input_quits_without_a_result(feed, results, capsys, lines):
    feed(lines)
    cli.run_cli()
    assert "Goodbye!" in capsys.readouterr().out
    assert results == []


@pytest.mark.parametrize(
    "lines",
    [["1", "Alice, Red", "quit"], ["8", *CANDIDATES, "1", "1", "Quit"]],
)
def test_quit_leaves_from_name_prompts(feed, results, capsys, lines):
    feed([*lines, "unread"])
    cli.run_cli()
    assert "Goodbye!" in capsys.readouterr().out
    assert input() == "unread"
    assert results == []


def test_end_of_input_at_runoff_quits_without_a_result(feed, results, capsys):
    votes = ["v", "1", "1", "v", "1", "2", "v", "1", "3", "d"]
    feed(["2", *CANDIDATES, *votes])
    cli.run_cli()
    out = capsys.readouterr().out
    assert "Runoff Required" in out
    assert "Goodbye!" in out
    assert results == []


@pytest.mark.parametrize("answers", [[], ["n"]])
def test_end_of_input_after_an_election_quits(feed, results, capsys, answers):
    feed(["1", *CANDIDATES, "v", "1", "1", "d", *answers])
    cli.run_cli()
    assert "Goodbye!" in capsys.readouterr().out
    assert len(results) == 1


# ─────────────────────────────────────────────────────────────────────────────
# Markup in names
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["Al [/]", "Al [jr]", "Al\\"])
def test_markup_in_candidate_setup_is_shown(feed, capsys, name):
    feed([f"{name}, Red [x]", f"{name}, Blue", "Bob, Blue", "done"])
    candidates = cli.setup_candidates()
    out = capsys.readouterr().out
    assert [c.name for c in candidates] == [name, "Bob"]
    assert f"Added: {name} (Red [x])\n" in out
    assert f"'{name}' is already in the list" in out


@pytest.mark.parametrize("name", ["Al [/]", "Al [jr]", "Al\\"])
@pytest.mark.parametrize(
    "system_class, ballot",
    [
        (FPTPElection, ["1"]),
        (RCVElection, ["[/]", "1,2"]),
        (ApprovalElection, ["[/]", "1,2"]),
        (AMSElection, ["1", "1"]),
    ],
)
def test_markup_in_voting_is_shown(feed, capsys, system_class, ballot, name):
    candidates = [Candidate(name, "Red [/x]"), Candidate("Bob", "Tan\\")]
    feed(["v", "1", *ballot, "r", "d"])
    cli.voting_loop(system_class(candidates), candidates)
    out = capsys.readouterr().out
    recorded, tally = out.split("✓")[1].split("\n", 1)
    assert name in recorded
    assert f"│ {name} " in tally
    assert "Red [/x]" in out
    assert "Tan\\ " in tally
    for text in (name, "Tan\\"):
        assert f"{text}\\" not in out
    assert "[/cyan]" not in out


def test_markup_in_runoff_announcement_is_shown(feed, capsys):
    candidates = [Candidate("Al [jr]", "Red [x]"), BOB]
    feed(["v", "1", "1", "v", "1", "2", "d"])
    with pytest.raises(EOFError):
        cli._two_round_flow(TwoRoundElection(candidates), candidates)
    out = capsys.readouterr().out
    assert "Runoff between: Al [jr] (Red [x]), Bob (Blue)" in out
    assert "Al [jr] (Red [x])  vs.  Bob (Blue)" in out


def test_markup_in_party_lists_is_shown(feed, capsys):
    candidates = [Candidate("Al", "Red\\"), BOB]
    feed(["1", "1", "done", "Zed [/], Red\\", "done"])
    cli._setup_ams(candidates)
    out = capsys.readouterr().out
    assert "  Red\\ list:" in out
    assert "Added list candidate: Zed [/] (Red\\)" in out


# ─────────────────────────────────────────────────────────────────────────────
# Candidate generation
# ─────────────────────────────────────────────────────────────────────────────


def test_generate_rejects_non_decimal_digits(feed, capsys):
    feed(["generate ²", "generate 2", "done"])
    assert len(cli.setup_candidates()) == 2
    assert "Use format:" in capsys.readouterr().out


def test_generate_warns_when_names_run_out(feed, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_FIRST_NAMES", ["Ann", "Ben"])
    monkeypatch.setattr(cli, "_LAST_NAMES", ["Lee"])
    feed(["generate 2", "generate 3", "done"])
    assert len(cli.setup_candidates()) == 2
    assert capsys.readouterr().out.count("Only 0 of 3 could be generated") == 1


# ─────────────────────────────────────────────────────────────────────────────
# Two-Round ballots
# ─────────────────────────────────────────────────────────────────────────────


def test_outright_majority_shows_round_1_once(feed, capsys):
    feed(["v", "3", "1", "d"])
    system = TwoRoundElection([ALICE, BOB])
    cli._two_round_flow(system, system.candidates)
    assert capsys.readouterr().out.count("Round 1 ") == 1


def test_runoff_needs_its_own_ballots(feed, results, capsys):
    round1 = ["v", "1", "1", "v", "1", "2", "v", "1", "3", "d"]
    feed([*round1, "d", "v", "3", "2", "r", "s", "2", "d"])
    system = TwoRoundElection([ALICE, BOB, CAROL])
    cli._two_round_flow(system, system.candidates)

    runoff = capsys.readouterr().out.split("ROUND 2")[1]
    assert "No ballots cast yet" in runoff
    assert "Ballots cast: 3 " in runoff
    assert "Running Tally  (3 ballots)" in runoff
    assert "100.0%" in runoff
    assert "Total: 5" in runoff
    assert len(system.round1_ballots) == 3
    assert len(system.round2_ballots) == 5
    assert results[0][1].winners == [BOB]


# ─────────────────────────────────────────────────────────────────────────────
# AMS setup
# ─────────────────────────────────────────────────────────────────────────────


def test_ams_rejects_invalid_seat_counts(feed, capsys):
    feed(["-1", "4", "3", "-2", "1001", "0", "done", "done", "done"])
    system = cli._setup_ams([ALICE, BOB, CAROL])
    assert (system.constituency_seats, system.list_seats) == (3, 0)
    out = capsys.readouterr().out
    assert out.count("Enter a number between 0 and 3.") == 2
    assert out.count("Enter a number between 0 and 1000.") == 2
    assert "unfilled" not in out


def test_ams_needs_at_least_one_seat(feed, capsys):
    feed(["0", "0", "1", "done", "done", "done"])
    system = cli._setup_ams([ALICE, BOB, CAROL])
    assert (system.constituency_seats, system.list_seats) == (0, 1)
    assert "Enter a number between 1 and 1000." in capsys.readouterr().out


@pytest.mark.parametrize(
    "blue_list, warning",
    [
        (["X, Blue"], "at least 1 will stay unfilled"),
        (["X, Blue", "X, Blue"], "at least 1 will stay unfilled"),
        (["X, Blue", "Y, Blue"], "Short lists: Red."),
    ],
)
def test_ams_warns_about_short_lists(feed, capsys, blue_list, warning):
    feed(["1", "2", *blue_list, "done", "done"])
    system = cli._setup_ams([ALICE, BOB])
    names = [c.name for c in system.party_lists["Blue"]]
    assert len(names) == len(set(names))
    assert warning in capsys.readouterr().out


def test_ams_lists_reject_other_parties(feed, capsys):
    feed(["1", "1", "X, Red", "Y, Blue", "done", "Z, Red", "done"])
    system = cli._setup_ams([ALICE, BOB])
    lists = {p: [c.name for c in cs] for p, cs in system.party_lists.items()}
    assert lists == {"Blue": ["Y"], "Red": ["Z"]}
    assert "Only Blue candidates can be on this list." in capsys.readouterr().out


def test_ams_accepts_full_lists_without_warning(feed, capsys):
    feed(["1", "1", "X, Blue", "done", "Y, Red", "done"])
    cli._setup_ams([ALICE, BOB])
    assert "unfilled" not in capsys.readouterr().out


# ─────────────────────────────────────────────────────────────────────────────
# Invalid ballots
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "system_class, lines, expected",
    [
        (FPTPElection, ["x", "9", "2"], BOB),
        (RCVElection, ["", "x", "1,1", "9", "2,1"], [BOB, ALICE]),
        (ApprovalElection, ["", "x", "9", "2,1"], {ALICE, BOB}),
        (AMSElection, ["x", "9", "2", "x", "9", "1"], (BOB, "Blue")),
    ],
)
def test_invalid_ballot_is_asked_again(feed, system_class, lines, expected):
    system = system_class([ALICE, BOB])
    feed(lines)
    cli._cast_manual_ballot(system, system.candidates, 2)
    assert system.ballots == [expected, expected]


# ─────────────────────────────────────────────────────────────────────────────
# Re-running under another system
# ─────────────────────────────────────────────────────────────────────────────


def test_rerun_reuses_compatible_ballots(feed, results, capsys):
    feed(["3", *CANDIDATES, "v", "2", "2,1", "d"])
    feed(["y", "4", "2", "y", "5", "n", "n"])
    cli.run_cli()

    systems = [system for system, _ in results]
    assert [type(s) for s in systems] == [RCVElection, STVElection, BordaElection]
    assert systems[1].seats == 2
    assert all(s.candidates == [ALICE, BOB, CAROL] for s in systems)
    assert all(s.ballots == [[BOB, ALICE]] * 2 for s in systems)
    assert "Reusing 2 ballot(s)" in capsys.readouterr().out


def test_rerun_collects_new_ballots_when_incompatible(feed, results, capsys):
    feed(["1", *CANDIDATES, "v", "1", "1", "d"])
    feed(["y", "6", "v", "1", "2,3", "d", "n", "n"])
    cli.run_cli()

    system, _ = results[1]
    assert system.candidates == [ALICE, BOB, CAROL]
    assert system.ballots == [{BOB, CAROL}]
    out = capsys.readouterr().out
    assert "Approval Voting needs approval ballots" in out
    assert "Reusing" not in out


def test_rerun_uses_round_1_ballots_and_collects_a_runoff(feed, results):
    votes = ["v", "1", "1", "v", "1", "2", "v", "1", "3", "d"]
    feed(["2", *CANDIDATES, *votes, "v", "1", "1", "d"])
    feed(["y", "1", "y", "2", "v", "1", "2", "d", "n", "n"])
    cli.run_cli()

    first, fptp, second = [system for system, _ in results]
    assert fptp.ballots == [ALICE, BOB, CAROL]
    assert second.round1_ballots == [ALICE, BOB, CAROL]
    assert first.round2_ballots == [ALICE]
    assert second.round2_ballots == [BOB]


@pytest.mark.parametrize(
    "system_class, ballot",
    [(RCVElection, [ALICE, BOB]), (ApprovalElection, {ALICE, BOB})],
)
def test_reused_ballots_are_copies(feed, system_class, ballot):
    previous = system_class([ALICE, BOB])
    previous.cast_ballot(ballot)
    system = system_class([ALICE, BOB])
    cli._reuse_ballots(previous, system)
    system.ballots[0].clear()
    system.ballots.clear()
    assert previous.ballots == [ballot]


def test_reused_ams_ballots_keep_both_votes(feed):
    previous = AMSElection([ALICE, BOB], seats=2)
    previous.cast_ballot(ALICE, "Blue")
    system = AMSElection([ALICE, BOB], seats=3)
    cli._reuse_ballots(previous, system)
    assert system.constituency_ballots == [ALICE]
    assert system.party_ballots == ["Blue"]


def test_declining_a_rerun_starts_afresh(feed, results):
    feed(["1", *CANDIDATES, "v", "1", "1", "d", "", ""])
    feed(["1", "Dan, Red", "Eve, Blue", "done", "v", "1", "2", "d", "n", "n"])
    cli.run_cli()

    system, _ = results[1]
    assert [c.name for c in system.candidates] == ["Dan", "Eve"]
    assert [b.name for b in system.ballots] == ["Eve"]

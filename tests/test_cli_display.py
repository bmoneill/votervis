"""Tests for the results display helpers in cli.py."""

import io

import pytest
from rich.console import Console

from votervis import cli
from votervis.candidate import Candidate
from votervis.result import ElectionResult
from votervis.systems import (
    AMSElection,
    ApprovalElection,
    BordaElection,
    CondorcetElection,
    ElectionSystem,
    FPTPElection,
    RCVElection,
    STVElection,
    TwoRoundElection,
)


@pytest.fixture
def output(monkeypatch):
    """Redirect the module-level console to a wide, plain-text buffer."""
    buffer = io.StringIO()
    monkeypatch.setattr(cli, "console", Console(file=buffer, width=200))
    return buffer


def _run(system_class, candidates):
    """Cast one ballot for the first candidate and return (result, system)."""
    system = system_class(candidates)
    first = candidates[0]
    if system_class is AMSElection:
        system.cast_ballot(first, first.party)
    elif system_class in (FPTPElection, TwoRoundElection):
        system.cast_ballot(first)
    else:
        system.cast_ballot([first])
    if system_class is TwoRoundElection:
        return system.finalize_round1(), system
    return system.run_election(), system


# ─────────────────────────────────────────────────────────────────────────────
# Dispatch
# ─────────────────────────────────────────────────────────────────────────────

_HEADINGS = [
    (FPTPElection, "Results"),
    (TwoRoundElection, "Round 1"),
    (RCVElection, "ELECTED"),
    (STVElection, "Droop Quota"),
    (BordaElection, "Borda Count Results"),
    (ApprovalElection, "Approval Voting Results"),
    (CondorcetElection, "Pairwise Comparison Matrix"),
    (AMSElection, "Constituency Winners"),
]


@pytest.mark.parametrize("system_class, heading", _HEADINGS)
def test_display_is_chosen_by_class_not_name(output, system_class, heading):
    result, system = _run(
        system_class, [Candidate("Alice", "Red"), Candidate("Bob", "Blue")]
    )
    result.system_name = "Renamed"
    cli.display_results(result, system)
    assert heading in output.getvalue()


def test_unknown_system_uses_generic_table(output):
    class OtherSystem(ElectionSystem):
        ballot_type = None

        def run_election(self):
            return ElectionResult(
                system_name="Borda-like",
                winners=[self.candidates[0]],
                vote_counts={"Alice": 1},
                total_ballots=1,
            )

    system = OtherSystem([Candidate("Alice", "Red")])
    cli.display_results(system.run_election(), system)
    assert "100.0%" in output.getvalue()
    assert "Borda Count Results" not in output.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Markup in names
# ─────────────────────────────────────────────────────────────────────────────

_NAMES = ["Al [/]", "Al [jr]", "Al [red]", "Al\\", "Al\\\\", "Al\\\\\\", "Al \\[jr]"]


@pytest.mark.parametrize("name", _NAMES)
@pytest.mark.parametrize("style", ["", "bold green"])
def test_styled_shows_text_literally(output, name, style):
    cli.console.print(cli._styled(name, style))
    assert output.getvalue() == f"{name}\n"


@pytest.mark.parametrize("system_class", [cls for cls, _ in _HEADINGS])
@pytest.mark.parametrize("name", _NAMES)
def test_names_and_parties_are_shown_literally(output, system_class, name):
    result, system = _run(
        system_class, [Candidate(name, f"P {name}"), Candidate("Bob", f"Q {name}")]
    )
    cli.display_results(result, system)
    text = output.getvalue()
    assert f"{name} (P {name})" in text  # winner line
    assert f" {name} " in text.split("╯", 1)[1]  # tables
    assert "[/" not in text.replace(name, "")


def test_empty_message_leaves_no_blank_lines(output):
    result, system = _run(RCVElection, [Candidate("Al", "Red"), Candidate("Bo", "")])
    assert result.message == ""
    cli.display_results(result, system)
    panel = output.getvalue().split("╰")[0].splitlines()
    assert "Winner(s):" in panel[-1]


def test_emoji_codes_are_shown_literally():
    with cli.console.capture() as capture:
        cli.console.print(cli._styled("Ann :cat:", "cyan"))
    assert "Ann :cat:" in capture.get()


def test_messages_and_round_notes_are_shown_literally(output):
    result, system = _run(RCVElection, [Candidate("Al", "Red"), Candidate("Bo", "")])
    result.message = "Message [/] \\"
    result.rounds[0].note = "Note [/] \\"
    cli.display_results(result, system)
    assert "Message [/] \\ " in output.getvalue()
    assert "Note [/] \\\n" in output.getvalue()


def test_matrix_header_is_truncated_before_escaping(output):
    result, system = _run(
        CondorcetElection, [Candidate("Alexander [jr] X", "Red"), Candidate("Bo", "")]
    )
    cli.display_results(result, system)
    header = next(ln for ln in output.getvalue().splitlines() if "↓ beats →" in ln)
    assert header.split("→")[1].split() == ["1.", "Alexander", "[jr]", "2.", "Bo"]


def test_matrix_tells_similar_names_apart(output):
    names = ["Alexander Smithson", "Alexander Smithfield"]
    result, system = _run(CondorcetElection, [Candidate(n, "Red") for n in names])
    cli.display_results(result, system)
    matrix = output.getvalue().split("↓ beats →")[1]
    for text in ("1. Alexander Smit", "2. Alexander Smit"):
        assert text in matrix.splitlines()[0]
    for idx, name in enumerate(names, 1):
        assert f"{idx}. {name}" in matrix


# ─────────────────────────────────────────────────────────────────────────────
# AMS seat allocation
# ─────────────────────────────────────────────────────────────────────────────


def _allocation_rows(dhondt, constituency, list_winners=()):
    """Render an AMS result and return the seat allocation table's rows."""
    winners = [*constituency, *list_winners]
    result = ElectionResult(
        system_name=AMSElection.name,
        winners=winners,
        vote_counts={},
        total_ballots=1,
        seats=len(winners),
        seat_types={
            **{c.name: "constituency" for c in constituency},
            **{c.name: "list" for c in list_winners},
        },
        dhondt_allocation=dhondt,
    )
    buffer = cli.console.file
    cli.display_results(result, AMSElection(winners))
    table = buffer.getvalue().split("D'Hondt Seat Allocation")[1].split("╯")[0]
    return [
        [cell.strip() for cell in line.split("│")[1:-1]]
        for line in table.splitlines()
        if "│" in line
    ]


def test_ams_table_separates_constituency_and_list_seats(output):
    a, b, c = (Candidate(n, p) for n, p in [("A", "Red"), ("B", "Red"), ("C", "Blue")])
    assert _allocation_rows({"Blue": 1, "Red": 2}, [a], [b, c]) == [
        ["Party", "Total", "Constituency", "List"],
        ["Red", "2", "1", "1"],
        ["Blue", "1", "0", "1"],
    ]


def test_ams_table_includes_constituency_seats_beyond_allocation(output):
    a, b, c = (Candidate(n, p) for n, p in [("A", "Red"), ("B", "Red"), ("C", "Blue")])
    assert _allocation_rows({"Green": 1, "Red": 1}, [a, b, c]) == [
        ["Party", "Total", "Constituency", "List"],
        ["Red", "2", "2", "0"],
        ["Green", "1", "0", "1"],
        ["Blue", "1", "1", "0"],
    ]

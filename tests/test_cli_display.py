"""Tests for the results display helpers in cli.py."""

import io

import pytest
from rich.console import Console

import cli
from candidate import Candidate
from result import ElectionResult
from systems import (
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

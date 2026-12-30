"""Known-answer tests for the single-winner systems, with tallies worked out by hand."""

from votervis.candidate import Candidate
from votervis.systems import (
    ApprovalElection,
    BordaElection,
    CondorcetElection,
    FPTPElection,
    RCVElection,
    TwoRoundElection,
)

A, B, C, D, E = (Candidate(name, "Independent") for name in "ABCDE")


def run(system, *ballots):
    """Cast (count, ballot) pairs and return the result."""
    for count, ballot in ballots:
        for _ in range(count):
            system.cast_ballot(ballot)
    return system.run_election()


# ── First Past the Post ──────────────────────────────────────────────────────


def test_fptp_plurality_wins():
    result = run(FPTPElection([A, B, C]), (3, A), (2, B), (2, C))
    assert result.winners == [A]
    assert result.vote_counts == {"A": 3, "B": 2, "C": 2}


def test_fptp_tie_has_joint_winners():
    result = run(FPTPElection([A, B, C]), (2, A), (2, B), (1, C))
    assert result.winners == [A, B]


# ── Approval Voting ──────────────────────────────────────────────────────────


def test_approval_counts_every_approval():
    result = run(ApprovalElection([A, B, C]), (2, {A, B}), (1, {B, C}))
    assert result.winners == [B]
    assert result.vote_counts == {"A": 2, "B": 3, "C": 1}


def test_approval_tie_has_joint_winners():
    result = run(ApprovalElection([A, B, C]), (2, {A, B}), (1, {C}))
    assert result.winners == [A, B]


# ── Borda Count ──────────────────────────────────────────────────────────────


def test_borda_can_beat_first_choice_majority():
    # A: 3x2 = 6, B: 3x1 + 2x2 = 7, C: 2x1 = 2
    result = run(BordaElection([A, B, C]), (3, [A, B, C]), (2, [B, C, A]))
    assert result.winners == [B]
    assert result.vote_counts == {"A": 6, "B": 7, "C": 2}


def test_borda_tie_has_joint_winners():
    # A: 2x2 = 4, B: 2x1 + 2 = 4, C: 1
    result = run(BordaElection([A, B, C]), (2, [A, B, C]), (1, [B, C, A]))
    assert result.winners == [A, B]


def test_borda_unranked_candidates_score_nothing():
    result = run(BordaElection([A, B, C]), (1, [C]))
    assert result.vote_counts == {"A": 0, "B": 0, "C": 2}


# ── Condorcet (Schulze) ──────────────────────────────────────────────────────


def test_condorcet_winner_beats_everyone():
    # B beats A 3-2 and C 3-2 with only one first choice
    result = run(CondorcetElection([A, B, C]), (2, [A, B, C]), (2, [C, B, A]), (1, [B]))
    assert result.winners == [B]
    assert result.pairwise["B"] == {"A": 3, "B": 0, "C": 3}


def test_schulze_resolves_cycle():
    # The 45-voter example from Schulze's paper, won by E
    result = run(
        CondorcetElection([A, B, C, D, E]),
        (5, [A, C, B, E, D]),
        (5, [A, D, E, C, B]),
        (8, [B, E, D, A, C]),
        (3, [C, A, B, E, D]),
        (7, [C, A, E, B, D]),
        (2, [C, B, A, D, E]),
        (7, [D, C, E, B, A]),
        (8, [E, B, A, D, C]),
    )
    assert result.winners == [E]


def test_condorcet_pairwise_tie_is_not_called_a_cycle():
    # A ties B 2-2 and beats C 3-1; C beats B 3-1, so A beats B through C.
    system = CondorcetElection([A, B, C])
    result = run(system, (1, [A, C, B]), (1, [C, B, A]), (1, [A, C]), (1, [B, A, C]))
    assert result.winners == [A]
    assert "ties at least one direct comparison" in result.message
    assert "cycle" not in result.message


def test_condorcet_tie_has_joint_winners():
    result = run(CondorcetElection([A, B]), (1, [A, B]), (1, [B, A]))
    assert result.winners == [A, B]


# ── Ranked-Choice Voting ─────────────────────────────────────────────────────


def test_rcv_transfers_eliminated_votes():
    # C is eliminated and passes 2 votes to B, who then leads A 5-4
    result = run(RCVElection([A, B, C]), (4, [A]), (3, [B]), (2, [C, B]))
    assert result.winners == [B]
    assert result.vote_counts == {"A": 4, "B": 5}
    assert [r.note for r in result.rounds] == ["", ""]


def test_rcv_majority_ignores_exhausted_ballots():
    # C's ballots exhaust, so A's 4 of the 7 still active is a majority
    result = run(RCVElection([A, B, C]), (4, [A]), (3, [B]), (2, [C]))
    assert result.winners == [A]
    assert result.vote_counts == {"A": 4, "B": 3}


def test_rcv_ties_favour_earlier_name():
    result = run(RCVElection([C, B, A]), (1, [A]), (1, [B]), (1, [C]))
    assert [r.eliminated for r in result.rounds] == ["C", None]
    assert result.winners == [A]
    assert all("broken alphabetically" in r.note for r in result.rounds)


def test_rcv_all_ballots_exhausted_compares_whole_name():
    names = ["Bob", "bea", "Ben"]
    candidates = [Candidate(name, "Independent") for name in names]
    result = run(RCVElection(candidates), (2, []))
    assert [w.name for w in result.winners] == ["bea"]
    assert "(bea, Ben, Bob) broken alphabetically" in result.rounds[0].note


# ── Two-Round System ─────────────────────────────────────────────────────────


def test_two_round_outright_majority():
    result = run(TwoRoundElection([A, B, C]), (3, A), (1, B), (1, C))
    assert result.winners == [A]
    assert not result.needs_runoff


def test_two_round_counts_final_round_ballots():
    system = TwoRoundElection([A, B, C])
    first = run(system, (2, A), (2, B), (1, C))
    assert first.runoff_candidates == [A, B]
    assert "Tie" not in first.rounds[0].note  # both tied candidates got through

    result = run(system, (1, A), (3, B))
    assert result.winners == [B]
    assert result.total_ballots == 4
    assert system.ballot_count == 9


def test_two_round_tie_for_runoff_place():
    system = TwoRoundElection([C, B, A])
    first = run(system, (3, A), (2, B), (2, C))
    assert first.runoff_candidates == [A, B]
    tie = "Tie for a runoff place (B, C) broken alphabetically."
    assert tie in first.message
    assert tie in first.rounds[0].note

    result = run(system, (1, A))
    assert tie in result.rounds[0].note


def test_two_round_runoff_tie_has_joint_winners():
    system = TwoRoundElection([A, B, C])
    run(system, (2, A), (2, B), (1, C))
    assert run(system, (2, A), (2, B)).winners == [A, B]

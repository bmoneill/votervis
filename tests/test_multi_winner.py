"""Known-answer tests for STV and AMS, with tallies worked out by hand."""

import pytest

from votervis.candidate import Candidate
from votervis.systems import AMSElection, STVElection

A, B, C, D = (Candidate(name, "Independent") for name in "ABCD")


def run_stv(candidates, seats, *ballots):
    """Cast (count, ranking) pairs and return the result."""
    system = STVElection(candidates, seats=seats)
    for count, ranking in ballots:
        for _ in range(count):
            system.cast_ballot(ranking)
    return system.run_election()


def run_ams(system, *ballots):
    """Cast (count, candidate, party) triples and return the result."""
    for count, candidate, party in ballots:
        for _ in range(count):
            system.cast_ballot(candidate, party)
    return system.run_election()


def party_list(party, size):
    """Return list candidates named e.g. Red1, Red2."""
    return [Candidate(f"{party}{i}", party) for i in range(1, size + 1)]


# ── Single Transferable Vote ─────────────────────────────────────────────────


def test_stv_exact_quota_uses_up_ballots():
    # Quota 8 // 3 + 1 = 3. A has no surplus, so B stays on 2 and C is elected.
    result = run_stv([A, B, C], 2, (3, [A, B]), (3, [C]), (2, [B]))
    assert result.winners == [A, C]
    assert result.rounds[1].vote_counts == {"B": 2, "C": 3}
    # A and C tie, but both are elected whichever goes first
    assert [r.note for r in result.rounds] == ["", ""]


def test_stv_transfers_surplus():
    # Quota 3. A's surplus of 3 moves 6 ballots at half value: B gets 3.
    result = run_stv([A, B, C], 2, (6, [A, B]), (2, [C]))
    assert result.winners == [A, B]
    assert result.rounds[1].vote_counts == {"B": 3, "C": 2}


def test_stv_fractional_weights_keep_exact_ties():
    # Quota 10 // 3 + 1 = 4. B gets 7 x 3/7 = 3, level with C, but adding up
    # floats gives slightly less and would eliminate B.
    result = run_stv([A, B, C], 2, (7, [A, B]), (3, [C]))
    assert result.rounds[1].eliminated == "C"
    assert "(B, C) broken alphabetically" in result.rounds[1].note
    assert result.winners == [A, B]


def test_stv_elimination_tie_favours_earlier_name():
    # Quota 3, so nobody is elected in round 1
    result = run_stv([C, B, A], 1, (2, [A]), (1, [B]), (1, [C]))
    assert result.rounds[0].eliminated == "C"
    assert "(B, C) broken alphabetically" in result.rounds[0].note
    assert result.winners == [A]


def test_stv_exhausted_ballots_leave_last_candidate_to_fill_seat():
    # Quota 3. C then B are eliminated with nowhere to transfer.
    result = run_stv([A, B, C], 1, (2, [A]), (1, [B]), (1, [C]))
    assert result.winners == [A]
    assert result.rounds[-1].vote_counts == {"A": 2}


def test_stv_reports_tie_that_changes_transfers():
    # Quota 10 // 4 + 1 = 3. A and B tie on 4 and A's surplus of 1 goes to B.
    result = run_stv([A, B, C, D], 3, (4, [A, B, C]), (4, [B, D]), (1, [C]), (1, [D]))
    assert "(A, B) broken alphabetically" in result.rounds[0].note
    assert result.rounds[1].vote_counts == {"B": 5, "C": 1, "D": 1}
    # B's surplus of 2 moves 5 votes at 2/5: C gets 0.4 and D gets 1.6
    assert result.rounds[2].vote_counts == {"C": 1.4, "D": 2.6}
    assert result.winners == [A, B, D]


# ── Additional Member System ─────────────────────────────────────────────────

RED = Candidate("Ann", "Red")
RED_2 = Candidate("Abe", "Red")
BLUE = Candidate("Bob", "Blue")


def test_ams_dhondt_allocation():
    # Highest eight quotients: 10, 8, 5, 4, 3.33, 3, 2.67, 2.5
    votes = {"P": 10, "Q": 8, "R": 3, "S": 2}
    lists = {party: party_list(party, 8) for party in votes}
    system = AMSElection([RED], seats=8, constituency_seats=0, party_lists=lists)
    result = run_ams(system, *((n, RED, party) for party, n in votes.items()))
    assert result.dhondt_allocation == {"P": 4, "Q": 3, "R": 1, "S": 0}
    assert len(result.winners) == 8


def test_ams_overhang_does_not_add_seats():
    # Red wins both constituencies with 1 of 6 party votes. Blue's fair share is
    # all 3 seats, but only the list seat is left.
    system = AMSElection(
        [RED, RED_2, BLUE],
        seats=3,
        constituency_seats=2,
        party_lists={"Red": party_list("Red", 3), "Blue": party_list("Blue", 3)},
    )
    result = run_ams(
        system, (1, RED, "Red"), (2, RED, "Blue"), (2, RED_2, "Blue"), (1, BLUE, "Blue")
    )
    assert [w.name for w in result.winners] == ["Ann", "Abe", "Blue1"]
    assert result.dhondt_allocation == {"Red": 2, "Blue": 1}


def test_ams_allocation_includes_party_without_party_votes():
    system = AMSElection(
        [RED, BLUE],
        seats=2,
        constituency_seats=1,
        party_lists={"Blue": party_list("Blue", 2)},
    )
    result = run_ams(system, (3, RED, "Blue"))
    assert [w.name for w in result.winners] == ["Ann", "Blue1"]
    assert result.dhondt_allocation == {"Red": 1, "Blue": 1}


def test_ams_reports_unfilled_seats():
    system = AMSElection(
        [RED],
        seats=5,
        constituency_seats=2,
        party_lists={"Red": party_list("Red", 1)},
    )
    result = run_ams(system, (1, RED, "Red"))
    assert [w.name for w in result.winners] == ["Ann", "Red1"]
    # One constituency has no candidate, so Red starts on 1 and gets all 3 list seats
    assert result.dhondt_allocation == {"Red": 4}
    assert "1 constituency seat(s) unfilled" in result.message
    assert "2 list seat(s) unfilled: party list too short (Red: 2)" in result.message


def test_ams_repeated_list_candidate_is_elected_once():
    gia = Candidate("Gia", "Red")
    system = AMSElection(
        [RED], seats=2, constituency_seats=0, party_lists={"Red": [gia, gia]}
    )
    result = run_ams(system, (1, RED, "Red"))
    assert result.winners == [gia]
    assert "1 list seat(s) unfilled" in result.message


def test_ams_candidate_on_two_lists_is_elected_once():
    # One seat each: Blue takes Gia, so Red moves on to Red1
    gia = Candidate("Gia", "Red")
    system = AMSElection(
        [RED],
        seats=2,
        constituency_seats=0,
        party_lists={"Red": [gia] + party_list("Red", 1), "Blue": [gia]},
    )
    result = run_ams(system, (1, RED, "Red"), (1, RED, "Blue"))
    assert [w.name for w in result.winners] == ["Gia", "Red1"]


def test_ams_constituency_tie_favours_earlier_name():
    system = AMSElection([BLUE, RED], seats=1, constituency_seats=1)
    result = run_ams(system, (1, RED, "Red"), (1, BLUE, "Blue"))
    assert result.winners == [RED]
    assert (
        "Tie for a constituency seat (Ann, Bob) broken alphabetically" in result.message
    )


@pytest.mark.parametrize("seats, tie_decides", [(1, True), (2, False)])
def test_ams_list_tie_reported_only_when_it_decides_a_seat(seats, tie_decides):
    lists = {"Red": party_list("Red", 2), "Blue": party_list("Blue", 2)}
    system = AMSElection([RED], seats=seats, constituency_seats=0, party_lists=lists)
    result = run_ams(system, (1, RED, "Red"), (1, RED, "Blue"))
    assert result.dhondt_allocation == {"Blue": 1, "Red": seats - 1}
    tie = "Tie for a list seat (Blue, Red) broken alphabetically"
    assert (tie in result.message) == tie_decides


@pytest.mark.parametrize("constituency_seats", [-1, 3])
def test_ams_rejects_impossible_constituency_seats(constituency_seats):
    with pytest.raises(ValueError):
        AMSElection([RED], seats=2, constituency_seats=constituency_seats)

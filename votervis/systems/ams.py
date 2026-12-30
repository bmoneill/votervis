"""
Additional Member System (AMS) implementation.

A mixed electoral system combining First-Past-The-Post constituency seats
with proportional D'Hondt list seats to produce an overall result that
approximates proportionality while retaining local representation.
"""

from collections import Counter

from votervis.candidate import Candidate
from votervis.result import ElectionResult
from votervis.systems.base import BallotType, ElectionSystem, name_order, tiebreak_note


class AdditionalMemberSystem(ElectionSystem):
    """
    Additional Member System (AMS) — mixed-member proportional system.

    Each voter casts two ballots:
      1. A *constituency ballot* for an individual candidate (FPTP).
      2. A *party ballot* for a party list (used for proportional top-up).

    Constituency seats are awarded by FPTP (highest vote-getters win).
    Party list seats are allocated using D'Hondt to compensate parties
    under-represented after the constituency round. A party that wins more
    constituencies than its proportional share keeps them, leaving fewer
    list seats for the others, so the total never exceeds the seats
    available. Candidates are drawn from party lists in ranked order,
    skipping anyone already elected via a constituency seat. Seats a party
    has too few list candidates to fill stay empty. Ties for a seat are
    broken alphabetically by candidate or party name.
    """

    name = "Additional Member System"
    description = (
        "Mixed-member proportional system: constituency seats by FPTP, "
        "list seats by D'Hondt to top up proportionality."
    )

    def __init__(
        self,
        candidates,
        seats=6,
        constituency_seats=None,
        party_lists=None,
    ):
        """
        Parameters
        ----------
        candidates : list[Candidate]
            All candidates standing in the election.
        seats : int
            Total seats to fill (constituency + list).
        constituency_seats : int | None
            Number of FPTP constituency seats. Defaults to seats // 2.
        party_lists : dict[str, list[Candidate]] | None
            Mapping of party name → ordered list of candidates (most
            preferred first) used for top-up list allocation.

        Raises
        ------
        ValueError
            If constituency_seats is negative or more than seats.
        """
        super().__init__(candidates, seats=seats)
        self.constituency_seats = (
            constituency_seats if constituency_seats is not None else seats // 2
        )
        if not 0 <= self.constituency_seats <= self.seats:
            raise ValueError("Constituency seats must be between 0 and total seats.")
        self.list_seats = self.seats - self.constituency_seats
        self.party_lists = party_lists or {}

        self.constituency_ballots: list = []  # list[Candidate]
        self.party_ballots: list = []  # list[str]
        # self.ballots stores (Candidate, str) tuples for ballot_count

    @property
    def ballot_type(self):
        return BallotType.AMS

    def cast_ballot(self, constituency_candidate: Candidate, party_name: str):
        """
        Record an AMS ballot (one constituency vote + one party vote).

        Parameters
        ----------
        constituency_candidate : Candidate
            The individual candidate chosen for the constituency seat.
        party_name : str
            The party chosen for the proportional list vote.

        Raises
        ------
        ValueError
            If constituency_candidate is not in self.candidates.
        """
        if constituency_candidate not in self.candidates:
            raise ValueError(f"{constituency_candidate} is not a registered candidate.")
        self.constituency_ballots.append(constituency_candidate)
        self.party_ballots.append(party_name)
        self.ballots.append((constituency_candidate, party_name))

    def run_election(self) -> ElectionResult:
        """
        Run the AMS election and return an ElectionResult.

        The returned result object has two dynamic attributes added:
            result.party_votes        — dict[party_name → vote_count]
            result.dhondt_allocation  — dict[party_name → total_seats_allocated],
                                        including constituency seats won
        """
        if not self.ballots:
            return ElectionResult(
                system_name=self.name,
                winners=[],
                vote_counts={c.name: 0 for c in self.candidates},
                total_ballots=0,
                seats=self.seats,
                message="No ballots cast.",
            )

        total_ballots = len(self.ballots)

        # ------------------------------------------------------------------ #
        # Step 1: Constituency seats — FPTP top-N
        # ------------------------------------------------------------------ #
        cand_counts = Counter(self.constituency_ballots)
        sorted_cands = sorted(
            self.candidates,
            key=lambda c: (-cand_counts.get(c, 0), name_order(c.name)),
        )
        constituency_winners = sorted_cands[: self.constituency_seats]
        tiebreaks = []

        # A tie matters only if it left someone without a seat
        if constituency_winners:
            cutoff = cand_counts[constituency_winners[-1]]
            losers = sorted_cands[self.constituency_seats :]
            if any(cand_counts[c] == cutoff for c in losers):
                tied = [c.name for c in sorted_cands if cand_counts[c] == cutoff]
                tiebreaks.append(tiebreak_note("a constituency seat", tied))

        # ------------------------------------------------------------------ #
        # Step 2: Party vote counts
        # Parties that won a constituency are included even with no party votes.
        # ------------------------------------------------------------------ #
        party_counts = Counter(self.party_ballots)
        constituency_won_by_party = Counter(c.party for c in constituency_winners)
        all_parties = sorted(
            party_counts.keys() | constituency_won_by_party.keys(), key=name_order
        )

        # ------------------------------------------------------------------ #
        # Step 3: D'Hondt allocation of the list seats
        # Each party starts from its constituency seats. Each round awards one
        # list seat to the party with the highest quotient
        # votes / (seats_so_far + 1).
        # ------------------------------------------------------------------ #
        allocation = {p: constituency_won_by_party[p] for p in all_parties}
        for _ in range(self.list_seats):
            quotients = {p: party_counts[p] / (allocation[p] + 1) for p in all_parties}
            winner_party = min(quotients, key=lambda p: (-quotients[p], name_order(p)))
            allocation[winner_party] += 1

        # Quotients only fall, so a tie decided a seat only if some party is still
        # waiting on the quotient that won the last one
        if self.list_seats > 0:
            cutoff = quotients[winner_party]
            waiting = [
                p
                for p in all_parties
                if party_counts[p] / (allocation[p] + 1) == cutoff
            ]
            if waiting:
                seated = [
                    p
                    for p in all_parties
                    if allocation[p] > constituency_won_by_party[p]
                    and party_counts[p] / allocation[p] == cutoff
                ]
                tiebreaks.append(tiebreak_note("a list seat", seated + waiting))

        # ------------------------------------------------------------------ #
        # Step 4: Assign list seats
        # Each party gets (D'Hondt allocation − constituency seats already won).
        # Candidates are drawn from the party list, skipping any already elected.
        # ------------------------------------------------------------------ #
        list_winners = []
        unfilled = {}  # party name → list seats left empty
        seat_types = {c.name: "constituency" for c in constituency_winners}
        elected_names = {c.name for c in constituency_winners}

        for party in all_parties:
            list_seats_for_party = allocation[party] - constituency_won_by_party[party]

            party_list = self.party_lists.get(party, [])
            for c in party_list:
                if list_seats_for_party == 0:
                    break
                if c.name in elected_names:
                    continue
                list_winners.append(c)
                seat_types[c.name] = "list"
                elected_names.add(c.name)
                list_seats_for_party -= 1

            if list_seats_for_party > 0:
                unfilled[party] = list_seats_for_party

        # ------------------------------------------------------------------ #
        # Build summary message
        # ------------------------------------------------------------------ #
        total_party_votes = sum(party_counts.values())
        party_pct = (
            {
                p: round(100 * party_counts[p] / total_party_votes, 1)
                for p in all_parties
            }
            if total_party_votes > 0
            else {p: 0.0 for p in all_parties}
        )

        alloc_summary = ", ".join(
            f"{p}: {allocation[p]} seats ({party_pct.get(p, 0)}% of party vote)"
            for p in all_parties
        )
        message = (
            f"{len(constituency_winners)} constituency seat(s) filled by FPTP; "
            f"{len(list_winners)} list seat(s) allocated by D'Hondt. "
            f"Party allocation — {alloc_summary}."
        )
        if len(constituency_winners) < self.constituency_seats:
            empty = self.constituency_seats - len(constituency_winners)
            message += f" {empty} constituency seat(s) unfilled: too few candidates."
        if unfilled:
            shortfalls = ", ".join(f"{p}: {n}" for p, n in unfilled.items())
            message += (
                f" {sum(unfilled.values())} list seat(s) unfilled: "
                f"party list too short ({shortfalls})."
            )
        for tie in tiebreaks:
            message += f" {tie}."

        result = ElectionResult(
            system_name=self.name,
            winners=constituency_winners + list_winners,
            vote_counts={c.name: cand_counts.get(c, 0) for c in self.candidates},
            total_ballots=total_ballots,
            seats=self.seats,
            seat_types=seat_types,
            message=message,
        )

        # Attach party-level data as dynamic attributes for CLI display
        result.party_votes = dict(party_counts)
        result.dhondt_allocation = dict(allocation)

        return result

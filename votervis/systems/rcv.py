"""
Ranked-Choice Voting (Instant Runoff Voting) implementation.

Single-winner election using iterative elimination of the last-place candidate
until one candidate holds a majority of active votes.
"""

from votervis.candidate import Candidate
from votervis.result import ElectionResult, RoundSummary
from votervis.systems.base import BallotType, ElectionSystem, name_order, tiebreak_note


class RankedChoiceVoting(ElectionSystem):
    """
    Instant Runoff Voting (IRV) — single-winner ranked-choice system.

    Voters rank candidates in order of preference. If no candidate achieves
    a majority (>50%) of first-choice votes, the candidate with the fewest
    votes is eliminated and their votes are redistributed to the next
    active preference on each ballot. Repeats until a winner emerges.
    Ties are broken alphabetically by name: the earlier name wins or stays in.
    """

    name = "Ranked-Choice Voting (IRV)"
    description = (
        "Single-winner IRV: voters rank candidates; the last-place candidate "
        "is eliminated each round until one candidate holds a majority."
    )

    @property
    def ballot_type(self):
        return BallotType.RANKED

    def cast_ballot(self, ranking: list["Candidate"]):
        """
        Record a ranked ballot.

        Parameters
        ----------
        ranking : list[Candidate]
            Candidates in order of preference, most preferred first.
            Partial rankings are allowed.
        """
        self.ballots.append(list(ranking))

    def run_election(self) -> ElectionResult:
        """
        Run the IRV election and return an ElectionResult.

        Returns an empty result (no winners) if no ballots have been cast.
        """
        if not self.ballots:
            return ElectionResult(
                system_name=self.name,
                winners=[],
                vote_counts={},
                total_ballots=0,
                seats=1,
                message="No ballots cast.",
            )

        active_candidates = set(self.candidates)
        rounds = []
        round_num = 1

        while True:
            # Count first-choice votes among still-active candidates
            counts = {c: 0 for c in active_candidates}
            for ballot in self.ballots:
                for candidate in ballot:
                    if candidate in active_candidates:
                        counts[candidate] += 1
                        break
                # Exhausted ballots contribute nothing

            total_active_votes = sum(counts.values())

            if total_active_votes == 0:
                # All ballots are exhausted — every candidate is tied on 0 votes
                winner = min(counts, key=lambda c: name_order(c.name), default=None)
                note = "All ballots exhausted."
                if len(counts) > 1:
                    tie = tiebreak_note("the win", (c.name for c in counts))
                    note += f" {tie}; {winner.name} wins."
                round_summary = RoundSummary(
                    round_number=round_num,
                    vote_counts={c.name: counts[c] for c in active_candidates},
                    elected=[winner.name] if winner else [],
                    note=note,
                )
                rounds.append(round_summary)
                final_counts = {c.name: counts[c] for c in active_candidates}
                return ElectionResult(
                    system_name=self.name,
                    winners=[winner] if winner else [],
                    vote_counts=final_counts,
                    total_ballots=len(self.ballots),
                    seats=1,
                    rounds=rounds,
                    message="All ballots exhausted before majority reached.",
                )

            # Check for majority winner
            for candidate, votes in counts.items():
                if votes > total_active_votes / 2:
                    final_counts = {c.name: counts[c] for c in active_candidates}
                    round_summary = RoundSummary(
                        round_number=round_num,
                        vote_counts=final_counts,
                        elected=[candidate.name],
                    )
                    rounds.append(round_summary)
                    return ElectionResult(
                        system_name=self.name,
                        winners=[candidate],
                        vote_counts=final_counts,
                        total_ballots=len(self.ballots),
                        seats=1,
                        rounds=rounds,
                    )

            # Two candidates and no majority means an exact tie
            if len(active_candidates) == 2:
                winner = min(counts, key=lambda c: name_order(c.name))
                tie = tiebreak_note("the win", (c.name for c in counts))
                final_counts = {c.name: counts[c] for c in active_candidates}
                round_summary = RoundSummary(
                    round_number=round_num,
                    vote_counts=final_counts,
                    elected=[winner.name],
                    note=f"No majority. {tie}; {winner.name} wins.",
                )
                rounds.append(round_summary)
                return ElectionResult(
                    system_name=self.name,
                    winners=[winner],
                    vote_counts=final_counts,
                    total_ballots=len(self.ballots),
                    seats=1,
                    rounds=rounds,
                )

            # Eliminate the candidate with the fewest votes (alphabetical tiebreak)
            min_votes = min(counts.values())
            min_candidates = sorted(
                [c for c, v in counts.items() if v == min_votes],
                key=lambda c: name_order(c.name),
            )
            eliminated = min_candidates[-1]
            active_candidates.remove(eliminated)
            note = ""
            if len(min_candidates) > 1:
                tie = tiebreak_note("fewest votes", (c.name for c in min_candidates))
                note = f"{tie}; {eliminated.name} is eliminated."

            round_summary = RoundSummary(
                round_number=round_num,
                vote_counts={c.name: counts[c] for c in counts},
                eliminated=eliminated.name,
                note=note,
            )
            rounds.append(round_summary)
            round_num += 1

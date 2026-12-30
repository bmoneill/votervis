"""
Convenience re-exports for all election systems.

Each concrete class is also available under the canonical API name used
by cli.py (e.g. FPTPElection, TwoRoundElection, …).
"""

from votervis.systems.ams import AdditionalMemberSystem as AMSElection
from votervis.systems.approval import ApprovalVoting as ApprovalElection
from votervis.systems.base import BallotType, ElectionSystem
from votervis.systems.borda import BordaCount as BordaElection
from votervis.systems.condorcet import CondorcetSchulze as CondorcetElection
from votervis.systems.fptp import FirstPastThePost as FPTPElection
from votervis.systems.rcv import RankedChoiceVoting as RCVElection
from votervis.systems.stv import SingleTransferableVote as STVElection
from votervis.systems.two_round import TwoRoundSystem as TwoRoundElection

__all__ = [
    "FPTPElection",
    "TwoRoundElection",
    "RCVElection",
    "STVElection",
    "BordaElection",
    "ApprovalElection",
    "CondorcetElection",
    "AMSElection",
    "BallotType",
    "ElectionSystem",
]

"""
VOTERVIS — Interactive CLI for the election simulator.

Entry point: run_cli()
"""

import signal
import sys
import random
from collections import Counter

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.rule import Rule
from rich.table import Table

from votervis.candidate import Candidate
from votervis.result import ElectionResult
from votervis.systems import (
    AMSElection,
    ApprovalElection,
    BordaElection,
    CondorcetElection,
    FPTPElection,
    RCVElection,
    STVElection,
    TwoRoundElection,
)
from votervis.systems.base import BallotType

# ─────────────────────────────────────────────────────────────────────────────
# Module-level console (shared by all helpers)
# ─────────────────────────────────────────────────────────────────────────────
console = Console(emoji=False)  # show names such as "Ann :cat:" as typed

# ─────────────────────────────────────────────────────────────────────────────
# Random candidate generation pools
# ─────────────────────────────────────────────────────────────────────────────
_FIRST_NAMES = [
    "Alice",
    "Bob",
    "Carol",
    "David",
    "Emma",
    "Frank",
    "Grace",
    "Henry",
    "Isla",
    "James",
    "Karen",
    "Liam",
    "Maya",
    "Noah",
    "Olivia",
    "Peter",
    "Quinn",
    "Rachel",
    "Samuel",
    "Tara",
    "Uma",
    "Victor",
    "Wendy",
    "Yasmine",
    "Ahmed",
    "Beatrice",
    "Carlos",
    "Diana",
    "Elena",
    "Felix",
    "Gabriella",
    "Hassan",
    "Ingrid",
    "Julian",
    "Katrina",
    "Lorenzo",
    "Miriam",
    "Nathan",
    "Priya",
    "Rosa",
    "Santiago",
    "Theresa",
    "Vladimir",
    "Willow",
    "Yusuf",
    "Zoe",
]
_LAST_NAMES = [
    "Smith",
    "Jones",
    "Williams",
    "Taylor",
    "Brown",
    "Davies",
    "Evans",
    "Wilson",
    "Thomas",
    "Roberts",
    "Johnson",
    "Walker",
    "Wright",
    "Robinson",
    "Harris",
    "Martin",
    "Jackson",
    "Lee",
    "Garcia",
    "Martinez",
    "Anderson",
    "Chen",
    "Patel",
    "Khan",
    "Ali",
    "Singh",
    "Nakamura",
    "Santos",
    "Oliveira",
    "Mueller",
    "Rossi",
    "Dubois",
    "Johansson",
    "Kowalski",
    "Novak",
    "Costa",
]
_PARTIES = [
    "Labour",
    "Conservative",
    "Liberal Democrat",
    "Green",
    "Reform",
    "Progressive",
    "Alliance",
    "National",
    "Social Democrat",
    "Libertarian",
    "Workers' Party",
    "Civic Alliance",
    "People's Party",
    "Future Party",
    "United Front",
    "Freedom Party",
    "New Democracy",
    "Independent",
]

# Most list seats AMS setup accepts, so that a mistyped number can't stall the count
_MAX_LIST_SEATS = 1000

# (class, menu label, one-line description)
_SYSTEMS: list[tuple] = [
    (
        FPTPElection,
        "First Past the Post (FPTP)",
        "Plurality — most votes wins, no majority required.",
    ),
    (
        TwoRoundElection,
        "Two-Round System",
        "Majority runoff — top two advance if no one clears 50 %.",
    ),
    (
        RCVElection,
        "Ranked-Choice Voting (IRV)",
        "Instant runoff — weakest candidates eliminated until majority.",
    ),
    (
        STVElection,
        "Single Transferable Vote (STV)",
        "Multi-seat proportional — votes transfer to fill all seats.",
    ),
    (
        BordaElection,
        "Borda Count",
        "Positional scoring — rank 1 earns n−1 pts, rank 2 earns n−2, etc.",
    ),
    (
        ApprovalElection,
        "Approval Voting",
        "Vote for as many candidates as you approve; most approvals wins.",
    ),
    (
        CondorcetElection,
        "Condorcet (Schulze Method)",
        "Finds the candidate who wins every head-to-head matchup via beatpaths.",
    ),
    (
        AMSElection,
        "Additional Member System (AMS)",
        "Mixed: constituency seats by FPTP + proportional party list seats.",
    ),
]


# SIGINT helper
def handle_sigint(sig, frame):
    print("\nGoodbye.")
    sys.exit(0)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────


def run_cli() -> None:
    """Main entry point for the VOTERVIS interactive CLI."""

    signal.signal(signal.SIGINT, handle_sigint)
    console.print(
        Panel.fit(
            "[bold cyan]VOTERVIS[/bold cyan]\n"
            "[dim]Election Simulation Tool[/dim]\n\n"
            "Simulate and compare [bold]8 electoral systems[/bold] interactively.\n"
            "Cast ballots by hand, generate random votes, or mix both.\n"
            "Full round-by-round breakdowns are displayed after each election.",
            title="[bold white on blue] VOTERVIS [/bold white on blue]",
            border_style="blue",
            padding=(1, 4),
        )
    )

    try:
        _election_loop()
    except EOFError:
        # End of input (Ctrl-D or exhausted piped input) quits from any prompt
        console.print()
    console.print("\n[bold cyan]Thanks for using VOTERVIS. Goodbye![/bold cyan]\n")


def _election_loop() -> None:
    """Run elections until the user chooses to quit."""
    previous = None  # last election, when its candidates are being reused
    while True:
        system_class = select_system()
        if system_class is None:
            return

        if previous is None:
            candidates = setup_candidates()

        # ── System-specific initialisation ──────────────────────────────────
        if system_class is STVElection:
            default_seats = max(1, len(candidates) // 3)
            console.print("\n[dim]STV is a multi-seat system.[/dim]")
            seats = IntPrompt.ask("  Number of seats to fill", default=default_seats)
            seats = max(1, min(seats, len(candidates) - 1))
            system = system_class(candidates, seats=seats)

        elif system_class is AMSElection:
            system = _setup_ams(candidates)

        else:
            system = system_class(candidates)

        if previous is not None:
            _reuse_ballots(previous, system)

        # ── Voting and results ──────────────────────────────────────────────
        if system_class is TwoRoundElection:
            _two_round_flow(system, candidates)
        else:
            if not system.ballots:
                voting_loop(system, candidates)
            result = system.run_election()
            display_results(result, system)

        console.print()
        if Confirm.ask(
            "[bold]Run the same candidates under another system?[/bold]", default=False
        ):
            previous = system
            continue
        previous = None

        if not Confirm.ask("[bold]Run another election?[/bold]", default=True):
            return


def _reuse_ballots(previous, system) -> None:
    """Copy the ballots of *previous* into *system* if both use the same ballot type."""
    if previous.ballot_type != system.ballot_type:
        console.print(
            f"\n  [dim]{system.name} needs {system.ballot_type.value} ballots; "
            f"the previous ones were {previous.ballot_type.value}. "
            "Please cast new ballots.[/dim]"
        )
        return

    # Runoff ballots only cover two candidates, so reuse round 1 alone
    if isinstance(previous, TwoRoundElection):
        ballots = previous.round1_ballots
    else:
        ballots = previous.ballots

    for ballot in ballots:
        if system.ballot_type == BallotType.AMS:
            system.cast_ballot(*ballot)
        else:
            system.cast_ballot(ballot)
    console.print(
        f"\n  [green]✓[/green] Reusing [bold]{len(ballots)}[/bold] ballot(s) "
        "from the previous election."
    )


# ─────────────────────────────────────────────────────────────────────────────
# System selection
# ─────────────────────────────────────────────────────────────────────────────


def select_system():
    """Show a numbered menu and return the chosen system class (or None to quit)."""
    console.print()
    console.print(Rule("[bold]Select Electoral System[/bold]", style="blue"))

    table = Table(
        box=box.SIMPLE_HEAD,
        show_header=True,
        header_style="bold magenta",
        padding=(0, 1),
    )
    table.add_column("#", style="bold", width=4, justify="right")
    table.add_column("System", style="bold cyan", min_width=36)
    table.add_column("Description", style="dim")

    for idx, (_, label, desc) in enumerate(_SYSTEMS, 1):
        table.add_row(str(idx), label, desc)
    table.add_row("[bold red]0[/bold red]", "[bold red]Quit[/bold red]", "")

    console.print(table)

    while True:
        choice = IntPrompt.ask("  Choose a system", default=1)
        if choice == 0:
            return None
        if 1 <= choice <= len(_SYSTEMS):
            cls, label, _ = _SYSTEMS[choice - 1]
            console.print(
                f"\n  [bold green]✓[/bold green] Selected: [bold cyan]{label}[/bold cyan]"
            )
            return cls
        console.print(
            f"  [yellow]⚠[/yellow]  Enter a number between 0 and {len(_SYSTEMS)}."
        )


# ─────────────────────────────────────────────────────────────────────────────
# Candidate setup
# ─────────────────────────────────────────────────────────────────────────────


def _generate_candidates(n: int, existing: list[Candidate]) -> list[Candidate]:
    """Return *n* randomly generated Candidate objects that don't clash with *existing*."""
    existing_names = {c.name for c in existing}
    # Assign parties first so each candidate within a batch gets a party drawn
    # from a small, consistent set — this makes elections more interesting.
    num_parties = max(2, min(len(_PARTIES), round(n**0.6)))
    parties = random.sample(_PARTIES, num_parties)

    # Build a large pool of unique full names then sample from it.
    all_names = [
        f"{first} {last}"
        for first in _FIRST_NAMES
        for last in _LAST_NAMES
        if f"{first} {last}" not in existing_names
    ]
    random.shuffle(all_names)
    chosen_names = all_names[:n]

    return [Candidate(name, random.choice(parties)) for name in chosen_names]


def setup_candidates() -> list:
    """Interactively collect candidates; returns list[Candidate]."""
    console.print()
    console.print(Rule("[bold]Candidate Setup[/bold]", style="blue"))
    console.print(
        "  [dim]Format: [bold]Name, Party[/bold]  — type [bold]done[/bold] when finished.[/dim]"
    )
    console.print(
        "  [dim]Or type [bold]generate N[/bold] to add N random candidates instantly.[/dim]"
    )
    console.print("  [dim]Type [bold]quit[/bold] to leave the program.[/dim]")
    console.print("  [dim]At least 2 candidates are required.[/dim]\n")

    candidates: list[Candidate] = []
    while True:
        entry = Prompt.ask(
            f"  Candidate {len(candidates) + 1}  [dim](or done)[/dim]"
        ).strip()

        if entry.lower() == "quit":
            raise EOFError  # run_cli() quits as at end of input
        if entry.lower() == "done":
            if len(candidates) < 2:
                console.print("  [yellow]⚠[/yellow]  Need at least 2 candidates.")
                continue
            break

        # ── generate N ───────────────────────────────────────────────────────
        parts_gen = entry.lower().split()
        if (
            len(parts_gen) == 2
            and parts_gen[0] == "generate"
            and parts_gen[1].isdecimal()
        ):
            n = int(parts_gen[1])
            if n < 1:
                console.print("  [yellow]⚠[/yellow]  Enter a positive number.")
                continue
            generated = _generate_candidates(n, candidates)
            for c in generated:
                candidates.append(c)
                console.print(
                    f"  [green]✓[/green] Generated: {_styled(str(c), 'cyan')}"
                )
            console.print(
                f"  [bold green]{len(generated)} candidate(s) added.[/bold green]"
            )
            if len(generated) < n:
                console.print(
                    f"  [yellow]⚠[/yellow]  Only {len(generated)} of {n} could be "
                    "generated: no unused names are left."
                )
            continue

        parts = [p.strip() for p in entry.split(",", 1)]
        if len(parts) != 2 or not parts[0] or not parts[1]:
            console.print(
                "  [yellow]⚠[/yellow]  Use format: [bold]Alice Smith, Labour[/bold]"
            )
            continue

        c = Candidate(parts[0], parts[1])
        if any(x.name == c.name for x in candidates):
            console.print(
                f"  [yellow]⚠[/yellow]  '{_styled(c.name)}' is already in the list."
            )
            continue

        candidates.append(c)
        console.print(f"  [green]✓[/green] Added: {_styled(str(c), 'cyan')}")

    console.print(
        f"\n  [bold green]{len(candidates)} candidates registered.[/bold green]"
    )
    return candidates


def _setup_ams(candidates: list) -> AMSElection:
    """Collect AMS-specific configuration and return a configured AMSElection."""
    n = len(candidates)
    console.print(
        "\n[dim]AMS splits seats between constituency FPTP winners and proportional party lists.[/dim]"
    )
    while True:
        con_seats = IntPrompt.ask("  Constituency seats", default=max(1, n // 2))
        if 0 <= con_seats <= n:
            break
        console.print(f"  [yellow]⚠[/yellow]  Enter a number between 0 and {n}.")

    # At least one seat must be filled overall
    min_list_seats = 0 if con_seats else 1
    while True:
        list_seats = IntPrompt.ask("  List (top-up) seats", default=max(1, n // 2))
        if min_list_seats <= list_seats <= _MAX_LIST_SEATS:
            break
        console.print(
            f"  [yellow]⚠[/yellow]  Enter a number between {min_list_seats} "
            f"and {_MAX_LIST_SEATS}."
        )

    parties = sorted({c.party for c in candidates})
    party_lists: dict[str, list] = {}

    console.print("\n[bold]Party List Setup[/bold]")
    console.print(
        "  [dim]Add list-only candidates for each party (additional to constituency candidates).[/dim]\n"
        "  [dim]Format: [bold]Name, Party[/bold] — type [bold]done[/bold] to move on.[/dim]\n"
        "  [dim]Type [bold]quit[/bold] to leave the program.[/dim]\n"
    )

    for party in parties:
        console.print(f"  {_styled(party, 'cyan')} list:")
        plist: list[Candidate] = []
        while True:
            entry = Prompt.ask(
                f"    List candidate {len(plist) + 1}  [dim](or done)[/dim]"
            ).strip()

            if entry.lower() == "done":
                break
            if entry.lower() == "quit":
                raise EOFError  # run_cli() quits as at end of input
            parts = [p.strip() for p in entry.split(",", 1)]
            if len(parts) != 2 or not parts[0] or not parts[1]:
                console.print(
                    "    [yellow]⚠[/yellow]  Use format: [bold]Name, Party[/bold]"
                )
                continue
            if parts[1] != party:
                console.print(
                    f"    [yellow]⚠[/yellow]  Only {_styled(party)} candidates can "
                    "be on this list."
                )
                continue
            lc = Candidate(parts[0], parts[1])
            if lc in plist:
                console.print(
                    f"    [yellow]⚠[/yellow]  '{_styled(lc.name)}' is already in the list."
                )
                continue
            plist.append(lc)
            console.print(
                f"    [green]✓[/green] Added list candidate: {_styled(str(lc), 'cyan')}"
            )
        party_lists[party] = plist

    # Warn when the lists are too short to fill the top-up seats
    available = len({c for plist in party_lists.values() for c in plist})
    short = [p for p in parties if len(party_lists[p]) < list_seats]
    if available < list_seats:
        console.print(
            f"  [yellow]⚠[/yellow]  Only {available} list candidate(s) for {list_seats} "
            f"list seat(s): at least {list_seats - available} will stay unfilled."
        )
    elif short:
        console.print(
            f"  [yellow]⚠[/yellow]  Some of the {list_seats} list seat(s) may stay "
            f"unfilled. Short lists: {_styled(', '.join(short))}."
        )

    total_seats = con_seats + list_seats
    return AMSElection(
        candidates,
        seats=total_seats,
        constituency_seats=con_seats,
        party_lists=party_lists,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Voting loop
# ─────────────────────────────────────────────────────────────────────────────


def _current_ballots(system) -> list:
    """Return the ballots cast in the current round (all ballots unless Two-Round)."""
    if isinstance(system, TwoRoundElection):
        return system.round1_ballots if system.round == 1 else system.round2_ballots
    return system.ballots


def voting_loop(system, candidates: list, label: str = "VOTING") -> None:
    """
    Interactive voting loop.  Returns when the user selects 'd' (done).

    Parameters
    ----------
    system    : any ElectionSystem subclass
    candidates: list of Candidate objects visible in this round's ballot UI
    label     : header text for the Rule divider
    """
    console.print()
    console.print(Rule(f"[bold]{label}[/bold]", style="blue"))
    console.print(
        f"  System: [cyan]{system.name}[/cyan]  │  "
        f"Ballot type: [dim]{system.ballot_type.value}[/dim]  │  "
        f"Candidates: {len(candidates)}"
    )
    console.print()

    while True:
        console.print(
            f"  [dim]Ballots cast:[/dim] [bold]{len(_current_ballots(system))}[/bold]"
            "    [[bold cyan]v[/bold cyan]] Cast vote"
            "    [[bold cyan]s[/bold cyan]] Simulate N votes"
            "    [[bold cyan]r[/bold cyan]] Running tally"
            "    [[bold cyan]d[/bold cyan]] Done"
        )
        action = (
            Prompt.ask("  Action", choices=["v", "s", "r", "d"], default="v")
            .strip()
            .lower()
        )

        if action == "v":
            count = IntPrompt.ask("  How many ballots to cast", default=1)
            if count < 1:
                console.print("  [yellow]⚠[/yellow]  Enter a positive number.")
                continue

            _cast_manual_ballot(system, candidates, count)

        elif action == "s":
            n = IntPrompt.ask("  Votes to simulate", default=10)
            if n > 0:
                _simulate_votes(system, candidates, n)
                console.print(
                    f"  [green]✓[/green] Simulated [bold]{n}[/bold] votes. "
                    f"Total: [bold]{len(_current_ballots(system))}[/bold]"
                )
            else:
                console.print("  [yellow]⚠[/yellow]  Enter a positive number.")

        elif action == "r":
            _running_tally(system, candidates)

        elif action == "d":
            if not _current_ballots(system):
                console.print(
                    "  [yellow]⚠[/yellow]  No ballots cast yet — please cast at least one."
                )
                continue
            break

        console.print()


def _cast_manual_ballot(system, candidates: list, count: int = 1) -> None:
    """Prompt the user to fill in one ballot, then submit it *count* times."""
    bt = system.ballot_type
    times = f" [dim]×{count}[/dim]" if count > 1 else ""

    # ── SINGLE ──────────────────────────────────────────────────────────────
    if bt == BallotType.SINGLE:
        console.print("\n  [bold]Candidates:[/bold]")
        for i, c in enumerate(candidates, 1):
            console.print(f"    [bold]{i}.[/bold] {_styled(str(c), 'cyan')}")
        while True:
            choice = IntPrompt.ask("  Enter candidate number")
            if 1 <= choice <= len(candidates):
                chosen = candidates[choice - 1]
                for _ in range(count):
                    system.cast_ballot(chosen)
                console.print(
                    f"  [green]✓[/green] Voted for {_styled(str(chosen), 'cyan')}{times}"
                )
                return
            console.print(
                f"  [yellow]⚠[/yellow]  Enter a number between 1 and {len(candidates)}."
            )

    # ── RANKED ───────────────────────────────────────────────────────────────
    elif bt == BallotType.RANKED:
        console.print(
            "\n  [bold]Rank the candidates[/bold] (comma-separated numbers, most preferred first)."
        )
        console.print("  [dim]You may rank all or just some. E.g., '2,1,3'[/dim]")
        for i, c in enumerate(candidates, 1):
            console.print(f"    [bold]{i}.[/bold] {_styled(str(c), 'cyan')}")
        while True:
            try:
                raw = Prompt.ask("  Your ranking").strip()
                indices = [int(p.strip()) for p in raw.split(",") if p.strip()]
                if not indices:
                    raise ValueError("Empty ranking")
                if any(i < 1 or i > len(candidates) for i in indices):
                    raise ValueError("Index out of range")
                if len(indices) != len(set(indices)):
                    raise ValueError("Duplicate entries")
                ranking = [candidates[i - 1] for i in indices]
                for _ in range(count):
                    system.cast_ballot(ranking)
                arrow = " → ".join(_styled(c.name, "cyan") for c in ranking)
                console.print(f"  [green]✓[/green] Recorded: {arrow}{times}")
                return
            except ValueError as exc:
                console.print(
                    f"  [yellow]⚠[/yellow]  Invalid ranking ({_styled(str(exc))}). Try again."
                )

    # ── APPROVAL ─────────────────────────────────────────────────────────────
    elif bt == BallotType.APPROVAL:
        console.print(
            "\n  [bold]Enter numbers of candidates you approve[/bold] (comma-separated)."
        )
        console.print("  [dim]E.g., '1,3'[/dim]")
        for i, c in enumerate(candidates, 1):
            console.print(f"    [bold]{i}.[/bold] {_styled(str(c), 'cyan')}")
        while True:
            try:
                raw = Prompt.ask("  Your approvals").strip()
                indices = list({int(p.strip()) for p in raw.split(",") if p.strip()})
                if not indices:
                    raise ValueError("No approvals entered")
                if any(i < 1 or i > len(candidates) for i in indices):
                    raise ValueError("Index out of range")
                approved = {candidates[i - 1] for i in indices}
                for _ in range(count):
                    system.cast_ballot(approved)
                labels = ", ".join(
                    _styled(c.name, "cyan")
                    for c in sorted(approved, key=lambda x: x.name)
                )
                console.print(f"  [green]✓[/green] Approved: {labels}{times}")
                return
            except ValueError as exc:
                console.print(
                    f"  [yellow]⚠[/yellow]  Invalid input ({_styled(str(exc))}). Use comma-separated numbers."
                )

    # ── AMS ──────────────────────────────────────────────────────────────────
    elif bt == BallotType.AMS:
        # Constituency vote
        console.print(
            "\n  [bold]Constituency vote[/bold] — choose your local candidate:"
        )
        for i, c in enumerate(candidates, 1):
            console.print(f"    [bold]{i}.[/bold] {_styled(str(c), 'cyan')}")
        con_cand = None
        while con_cand is None:
            choice = IntPrompt.ask("  Candidate number")
            if 1 <= choice <= len(candidates):
                con_cand = candidates[choice - 1]
            else:
                console.print(f"  [yellow]⚠[/yellow]  Enter 1–{len(candidates)}.")

        # Party vote
        parties = sorted({c.party for c in candidates})
        console.print("\n  [bold]Party vote[/bold] — choose a party:")
        for i, party in enumerate(parties, 1):
            console.print(f"    [bold]{i}.[/bold] {_styled(party)}")
        party_name = None
        while party_name is None:
            pchoice = IntPrompt.ask("  Party number")
            if 1 <= pchoice <= len(parties):
                party_name = parties[pchoice - 1]
            else:
                console.print(f"  [yellow]⚠[/yellow]  Enter 1–{len(parties)}.")

        for _ in range(count):
            system.cast_ballot(con_cand, party_name)
        console.print(
            f"  [green]✓[/green] Constituency: {_styled(con_cand.name, 'cyan')}  │  "
            f"Party: {_styled(party_name, 'cyan')}{times}"
        )


def _simulate_votes(system, candidates: list, n: int) -> None:
    """Generate *n* random ballots appropriate to *system*'s ballot type."""
    bt = system.ballot_type
    parties = sorted({c.party for c in candidates})

    for _ in range(n):
        if bt == BallotType.SINGLE:
            system.cast_ballot(random.choice(candidates))

        elif bt == BallotType.RANKED:
            k = random.randint(1, len(candidates))
            system.cast_ballot(random.sample(candidates, k))

        elif bt == BallotType.APPROVAL:
            k = random.randint(1, len(candidates))
            system.cast_ballot(set(random.sample(candidates, k)))

        elif bt == BallotType.AMS:
            system.cast_ballot(
                random.choice(candidates),
                random.choice(parties),
            )


def _running_tally(system, candidates: list) -> None:
    """Print a live tally of ballots cast so far in the current round."""
    bt = system.ballot_type
    ballots = _current_ballots(system)
    total = len(ballots)

    if bt == BallotType.SINGLE:
        counts = Counter(b.name for b in ballots)
        tbl = Table(
            title=f"Running Tally  ({total} ballots)",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan")
        tbl.add_column("Party", style="dim")
        tbl.add_column("Votes", justify="right")
        tbl.add_column("%", justify="right")
        for c in candidates:
            v = counts.get(c.name, 0)
            pct = f"{v / total:.1%}" if total else "—"
            tbl.add_row(_styled(c.name), _styled(c.party), str(v), pct)
        console.print(tbl)

    elif bt == BallotType.RANKED:
        first: Counter = Counter()
        for ballot in ballots:
            if ballot:
                first[ballot[0].name] += 1
        tbl = Table(
            title=f"Running Tally — First Choices  ({total} ballots)",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan")
        tbl.add_column("Party", style="dim")
        tbl.add_column("1st-Choice Votes", justify="right")
        tbl.add_column("%", justify="right")
        for c in candidates:
            v = first.get(c.name, 0)
            pct = f"{v / total:.1%}" if total else "—"
            tbl.add_row(_styled(c.name), _styled(c.party), str(v), pct)
        console.print(tbl)

    elif bt == BallotType.APPROVAL:
        counts: Counter = Counter()
        for approved in ballots:
            for c in approved:
                counts[c.name] += 1
        tbl = Table(
            title=f"Running Tally — Approvals  ({total} ballots)",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan")
        tbl.add_column("Party", style="dim")
        tbl.add_column("Approvals", justify="right")
        tbl.add_column("%", justify="right")
        for c in candidates:
            v = counts.get(c.name, 0)
            pct = f"{v / total:.1%}" if total else "—"
            tbl.add_row(_styled(c.name), _styled(c.party), str(v), pct)
        console.print(tbl)

    elif bt == BallotType.AMS:
        con_counts: Counter = Counter()
        party_counts: Counter = Counter()
        for ballot in ballots:
            con_cand, party = ballot[0], ballot[1]
            if con_cand:
                con_counts[con_cand.name] += 1
            party_counts[party] += 1

        con_tbl = Table(
            title=f"Constituency Votes  ({total} ballots)",
            box=box.ROUNDED,
            header_style="bold",
        )
        con_tbl.add_column("Candidate", style="cyan")
        con_tbl.add_column("Votes", justify="right")
        con_tbl.add_column("%", justify="right")
        for c in candidates:
            v = con_counts.get(c.name, 0)
            pct = f"{v / total:.1%}" if total else "—"
            con_tbl.add_row(_styled(c.name), str(v), pct)
        console.print(con_tbl)

        party_tbl = Table(title="Party Votes", box=box.ROUNDED, header_style="bold")
        party_tbl.add_column("Party", style="cyan")
        party_tbl.add_column("Votes", justify="right")
        party_tbl.add_column("%", justify="right")
        for party in sorted({c.party for c in candidates}):
            v = party_counts.get(party, 0)
            pct = f"{v / total:.1%}" if total else "—"
            party_tbl.add_row(_styled(party), str(v), pct)
        console.print(party_tbl)


# ─────────────────────────────────────────────────────────────────────────────
# Two-Round special flow
# ─────────────────────────────────────────────────────────────────────────────


def _two_round_flow(system, candidates: list) -> None:
    """Handle the complete Two-Round election, including optional runoff."""
    # ── Round 1 ─────────────────────────────────────────────────────────────
    if not system.ballots:
        voting_loop(system, candidates, label="ROUND 1 — VOTING")
    r1 = system.finalize_round1()

    if not r1.needs_runoff:
        # Direct majority — show full result panel and return
        display_results(r1, system)
        return

    console.print()
    console.print(Rule("[bold]Round 1 Results[/bold]", style="yellow"))
    _vote_table(
        r1.vote_counts,
        candidates,
        r1.winners,
        r1.total_ballots,
        title="Round 1",
    )
    console.print(f"\n  {_styled(r1.message, 'dim')}")

    # ── Announce runoff ──────────────────────────────────────────────────────
    names_str = "  vs.  ".join(
        _styled(str(c), "bold cyan") for c in r1.runoff_candidates
    )
    console.print()
    console.print(
        Panel(
            names_str,
            title="[bold yellow]→ Runoff Required[/bold yellow]",
            border_style="yellow",
            padding=(0, 2),
        )
    )

    # ── Round 2 ─────────────────────────────────────────────────────────────
    voting_loop(system, r1.runoff_candidates, label="ROUND 2 — RUNOFF")
    r2 = system.finalize_round2()
    display_results(r2, system)


# ─────────────────────────────────────────────────────────────────────────────
# Results display helpers
# ─────────────────────────────────────────────────────────────────────────────


def _styled(text: str, style: str = "") -> str:
    """Return *text* escaped for rich markup and wrapped in *style*, if given."""
    # escape() mishandles trailing backslashes, which would otherwise be shown
    # twice or escape the closing tag, so they are handled separately.
    body = text.rstrip("\\")
    slashes = text[len(body) :]
    if not style:
        return f"{escape(body)}{slashes}"
    return f"[{style}]{escape(body)}{slashes * 2}[/{style}]"


def _vote_table(
    vote_counts: dict,
    candidates: list,
    winners: list,
    total: int,
    title: str = "Results",
) -> None:
    """Render a Candidate / Party / Votes / % / ★ table."""
    winner_names = {w.name for w in winners}
    tbl = Table(title=title, box=box.ROUNDED, header_style="bold", show_footer=False)
    tbl.add_column("Candidate", style="cyan", min_width=18)
    tbl.add_column("Party", style="dim", min_width=12)
    tbl.add_column("Votes", justify="right")
    tbl.add_column("%", justify="right")
    tbl.add_column("", justify="center", width=3)

    for c in candidates:
        votes = vote_counts.get(c.name, 0)
        pct = f"{votes / total:.1%}" if total else "—"
        star = "[bold green]★[/bold green]" if c.name in winner_names else ""
        style = "bold green" if c.name in winner_names else ""
        tbl.add_row(
            _styled(c.name, style),
            _styled(c.party),
            f"{votes:g}",
            pct,
            star,
        )
    console.print(tbl)


def display_results(result: ElectionResult, system) -> None:
    """Render a full, system-specific results panel using rich formatting."""
    console.print()
    console.print(Rule("[bold green]ELECTION RESULTS[/bold green]", style="green"))

    message = f"\n\n{_styled(result.message, 'dim')}" if result.message else ""
    winner_str = (
        "  ".join(_styled(str(w), "bold green") for w in result.winners)
        or "[dim]No winner declared[/dim]"
    )
    console.print(
        Panel(
            f"[bold]System:[/bold]        {result.system_name}\n"
            f"[bold]Total ballots:[/bold] {result.total_ballots}\n"
            f"[bold]Seats:[/bold]         {result.seats}\n"
            f"[bold]Winner(s):[/bold]     {winner_str}"
            f"{message}",
            title="[bold green]RESULT[/bold green]",
            border_style="green",
        )
    )

    # ── First Past the Post ───────────────────────────────────────────────────
    if isinstance(system, FPTPElection):
        _vote_table(
            result.vote_counts,
            system.candidates,
            result.winners,
            result.total_ballots,
        )

    # ── Two-Round System ──────────────────────────────────────────────────────
    elif isinstance(system, TwoRoundElection):
        for rnd in result.rounds:
            rnd_cands = [c for c in system.candidates if c.name in rnd.vote_counts]
            rnd_winners = [
                c for c in system.candidates if c.name in (rnd.elected or [])
            ]
            rnd_total = int(sum(rnd.vote_counts.values()))
            _vote_table(
                rnd.vote_counts,
                rnd_cands,
                rnd_winners,
                rnd_total,
                title=f"Round {rnd.round_number}",
            )
            if rnd.note:
                console.print(f"  {_styled(rnd.note, 'dim')}\n")

    # ── Ranked-Choice Voting (IRV) ────────────────────────────────────────────
    elif isinstance(system, RCVElection):
        for rnd in result.rounds:
            rnd_cands = [c for c in system.candidates if c.name in rnd.vote_counts]
            rnd_total = sum(rnd.vote_counts.values())

            tbl = Table(
                title=f"Round {rnd.round_number}",
                box=box.SIMPLE_HEAD,
                header_style="bold",
            )
            tbl.add_column("Candidate", style="cyan", min_width=18)
            tbl.add_column("Votes", justify="right")
            tbl.add_column("%", justify="right")
            tbl.add_column("Status", justify="center")

            for c in rnd_cands:
                v = rnd.vote_counts.get(c.name, 0)
                pct = f"{v / rnd_total:.1%}" if rnd_total else "—"
                if c.name in (rnd.elected or []):
                    status, style = "[bold green]★ ELECTED[/bold green]", "bold green"
                elif c.name == rnd.eliminated:
                    status, style = "[bold red]✗ ELIMINATED[/bold red]", "dim red"
                else:
                    status, style = "", ""
                tbl.add_row(
                    _styled(c.name, style),
                    f"{v:g}",
                    pct,
                    status,
                )
            console.print(tbl)
            if rnd.note:
                console.print(f"  {_styled(rnd.note, 'dim')}\n")

    # ── Single Transferable Vote (STV) ────────────────────────────────────────
    elif isinstance(system, STVElection):
        if result.rounds and result.rounds[0].quota is not None:
            console.print(f"  [bold]Droop Quota:[/bold] {result.rounds[0].quota:g}\n")

        for rnd in result.rounds:
            rnd_cands = [c for c in system.candidates if c.name in rnd.vote_counts]
            quota = rnd.quota

            tbl = Table(
                title=f"Round {rnd.round_number}",
                box=box.SIMPLE_HEAD,
                header_style="bold",
            )
            tbl.add_column("Candidate", style="cyan", min_width=18)
            tbl.add_column("Votes", justify="right")
            if quota:
                tbl.add_column("vs Quota", justify="right")
            tbl.add_column("Status", justify="center")

            for c in rnd_cands:
                v = rnd.vote_counts.get(c.name, 0)
                if c.name in (rnd.elected or []):
                    status, style = "[bold green]★ ELECTED[/bold green]", "bold green"
                elif c.name == rnd.eliminated:
                    status, style = "[bold red]✗ ELIMINATED[/bold red]", "dim red"
                else:
                    status, style = "", ""
                row = [
                    _styled(c.name, style),
                    f"{v:g}",
                ]
                if quota:
                    diff = v - quota
                    diff_str = (
                        f"[green]+{diff:g}[/green]"
                        if diff >= 0
                        else f"[red]{diff:g}[/red]"
                    )
                    row.append(diff_str)
                row.append(status)
                tbl.add_row(*row)
            console.print(tbl)
            if rnd.note:
                console.print(f"  {_styled(rnd.note, 'dim')}\n")

        if result.winners:
            seat_tbl = Table(
                title="Seat Allocation",
                box=box.ROUNDED,
                header_style="bold green",
            )
            seat_tbl.add_column("Candidate", style="bold green", min_width=18)
            seat_tbl.add_column("Party", style="dim")
            for w in result.winners:
                seat_tbl.add_row(_styled(w.name), _styled(w.party))
            console.print(seat_tbl)

    # ── Borda Count ───────────────────────────────────────────────────────────
    elif isinstance(system, BordaElection):
        winner_names = {w.name for w in result.winners}
        tbl = Table(
            title="Borda Count Results",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan", min_width=18)
        tbl.add_column("Party", style="dim")
        tbl.add_column("Points", justify="right")
        tbl.add_column("", justify="center", width=3)
        for c in sorted(
            system.candidates, key=lambda x: -result.vote_counts.get(x.name, 0)
        ):
            pts = result.vote_counts.get(c.name, 0)
            star = "[bold green]★[/bold green]" if c.name in winner_names else ""
            style = "bold green" if c.name in winner_names else ""
            tbl.add_row(
                _styled(c.name, style),
                _styled(c.party),
                f"{pts:g}",
                star,
            )
        console.print(tbl)

    # ── Approval Voting ───────────────────────────────────────────────────────
    elif isinstance(system, ApprovalElection):
        winner_names = {w.name for w in result.winners}
        tbl = Table(
            title="Approval Voting Results",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan", min_width=18)
        tbl.add_column("Party", style="dim")
        tbl.add_column("Approvals", justify="right")
        tbl.add_column("% of Ballots", justify="right")
        tbl.add_column("", justify="center", width=3)
        for c in sorted(
            system.candidates, key=lambda x: -result.vote_counts.get(x.name, 0)
        ):
            approvals = result.vote_counts.get(c.name, 0)
            pct = (
                f"{approvals / result.total_ballots:.1%}"
                if result.total_ballots
                else "—"
            )
            star = "[bold green]★[/bold green]" if c.name in winner_names else ""
            style = "bold green" if c.name in winner_names else ""
            tbl.add_row(
                _styled(c.name, style),
                _styled(c.party),
                f"{approvals:g}",
                pct,
                star,
            )
        console.print(tbl)

    # ── Condorcet / Schulze ───────────────────────────────────────────────────
    elif isinstance(system, CondorcetElection):
        winner_names = {w.name for w in result.winners}
        tbl = Table(
            title="Schulze Method Results",
            box=box.ROUNDED,
            header_style="bold",
        )
        tbl.add_column("Candidate", style="cyan", min_width=18)
        tbl.add_column("Party", style="dim")
        tbl.add_column("Pairwise Wins", justify="right")
        tbl.add_column("", justify="center", width=3)
        for c in sorted(
            system.candidates, key=lambda x: -result.vote_counts.get(x.name, 0)
        ):
            wins = result.vote_counts.get(c.name, 0)
            star = "[bold green]★[/bold green]" if c.name in winner_names else ""
            style = "bold green" if c.name in winner_names else ""
            tbl.add_row(
                _styled(c.name, style),
                _styled(c.party),
                f"{wins:g}",
                star,
            )
        console.print(tbl)

        # Pairwise comparison matrix
        # result.pairwise is dict[name → dict[name → count]]
        pairwise = getattr(result, "pairwise", None)
        if pairwise:
            names = [c.name for c in system.candidates]
            matrix = Table(
                title="Pairwise Comparison Matrix  (row beats column)",
                box=box.SIMPLE_HEAD,
                header_style="bold magenta",
            )
            matrix.add_column("↓ beats →", style="bold", min_width=14)
            # Numbered, as names cut to the same 14 characters look alike
            for idx, name in enumerate(names, 1):
                matrix.add_column(f"{idx}. {_styled(name[:14])}", justify="right")
            for idx, row_name in enumerate(names, 1):
                row_data = [f"{idx}. {_styled(row_name)}"]
                for col_name in names:
                    if row_name == col_name:
                        row_data.append("[dim]—[/dim]")
                    else:
                        v = pairwise.get(row_name, {}).get(col_name, 0)
                        row_data.append(str(v))
                matrix.add_row(*row_data)
            console.print(matrix)

    # ── Additional Member System (AMS) ────────────────────────────────────────
    elif isinstance(system, AMSElection):
        party_votes = getattr(result, "party_votes", {})
        if party_votes:
            pt = Table(title="Party Votes", box=box.ROUNDED, header_style="bold")
            pt.add_column("Party", style="cyan")
            pt.add_column("Votes", justify="right")
            pt.add_column("%", justify="right")
            for party, votes in sorted(party_votes.items(), key=lambda x: -x[1]):
                pct = (
                    f"{votes / result.total_ballots:.1%}"
                    if result.total_ballots
                    else "—"
                )
                pt.add_row(_styled(party), str(votes), pct)
            console.print(pt)

        dhondt = getattr(result, "dhondt_allocation", {})
        if dhondt:
            con_seats = Counter(
                w.party
                for w in result.winners
                if result.seat_types.get(w.name) == "constituency"
            )
            # A party can win more constituency seats than D'Hondt allocates it
            totals = {
                party: max(dhondt.get(party, 0), con_seats[party])
                for party in [*dhondt, *(p for p in con_seats if p not in dhondt)]
            }
            dt = Table(
                title="D'Hondt Seat Allocation",
                box=box.ROUNDED,
                header_style="bold",
            )
            dt.add_column("Party", style="cyan")
            dt.add_column("Total", justify="right")
            dt.add_column("Constituency", justify="right")
            dt.add_column("List", justify="right")
            for party, seats in sorted(totals.items(), key=lambda x: -x[1]):
                dt.add_row(
                    _styled(party),
                    str(seats),
                    str(con_seats[party]),
                    str(seats - con_seats[party]),
                )
            console.print(dt)

        con_winners = [
            w for w in result.winners if result.seat_types.get(w.name) == "constituency"
        ]
        list_winners = [
            w for w in result.winners if result.seat_types.get(w.name) == "list"
        ]
        other = [
            w for w in result.winners if w not in con_winners and w not in list_winners
        ]

        if con_winners:
            ct = Table(
                title="Constituency Winners", box=box.ROUNDED, header_style="bold green"
            )
            ct.add_column("Candidate", style="bold green", min_width=18)
            ct.add_column("Party", style="dim")
            for w in con_winners:
                ct.add_row(_styled(w.name), _styled(w.party))
            console.print(ct)

        if list_winners:
            lt = Table(title="List Winners", box=box.ROUNDED, header_style="bold cyan")
            lt.add_column("Candidate", style="bold cyan", min_width=18)
            lt.add_column("Party", style="dim")
            for w in list_winners:
                lt.add_row(_styled(w.name), _styled(w.party))
            console.print(lt)

        if other:
            ot = Table(title="Other Winners", box=box.ROUNDED, header_style="bold")
            ot.add_column("Candidate", style="bold green", min_width=18)
            ot.add_column("Party", style="dim")
            for w in other:
                ot.add_row(_styled(w.name), _styled(w.party))
            console.print(ot)

    # ── Fallback ──────────────────────────────────────────────────────────────
    else:
        _vote_table(
            result.vote_counts,
            system.candidates,
            result.winners,
            result.total_ballots,
        )

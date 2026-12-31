<div align="center">
    <h1><b>votervis</b></h1>
    <h4>A voting system visualizer</h4>
    <a href="https://coveralls.io/github/bmoneill/votervis?branch=main"><img src="https://coveralls.io/repos/github/bmoneill/votervis/badge.svg?branch=main" alt="Coverage Status"></a>
</div>

## Overview

This program is a voting system visualizer that allows users to simulate elections
using different electoral systems. It provides a CLI interface to input
candidates and ballots, and then displays the results of the election based on
the selected voting system.

## Features

- Supports 8 different voting systems:
  - First Past the Post (Plurality)
  - Two-Round System (Majority runoff)
  - Ranked-Choice Voting (Instant runoff)
  - Single Transferable Vote (Multi-seat proportional)
  - Borda Count (Positional scoring)
  - Approval Voting (candidate with most approvals wins)
  - Condorcet (pairwise comparison)
  - Additional Member System (Combination of proportional and plurality)
- Allows users to input candidates and ballots through a command-line interface.
- Candidate, ballot generation
- Re-runs the same candidates and compatible ballots under another system
- Displays election results in a clear and concise manner.

## Same voters, eight results

One hundred voters and six candidates in three parties: Alice and Dev (Harbor),
Bruno and Elena (Orchard), Carmen and Felix (Summit). The voters fall into six
groups, each with its own order of preference:

| Voters | Preference, first to last                    | Approves |
|-------:|----------------------------------------------|----------|
|     32 | Bruno, Elena, Dev, Felix, Alice, Carmen      | first 1  |
|     20 | Felix, Carmen, Dev, Elena, Alice, Bruno      | first 3  |
|     15 | Alice, Dev, Elena, Carmen, Felix, Bruno      | first 1  |
|     14 | Elena, Alice, Carmen, Felix, Bruno, Dev      | first 3  |
|     11 | Carmen, Alice, Dev, Felix, Bruno, Elena      | first 2  |
|      8 | Felix, Dev, Elena, Bruno, Alice, Carmen      | first 3  |

Nobody changes their mind between elections, but every system elects someone
different:

| System                                    | Elected                     | Why                                                                   |
|-------------------------------------------|-----------------------------|-----------------------------------------------------------------------|
| First Past the Post                       | **Bruno**                   | Most first choices: 32                                                |
| Two-Round System                          | **Felix**                   | Makes the runoff in second place, then beats Bruno 68 to 32           |
| Ranked-Choice Voting                      | **Alice**                   | Gains transfers as others are eliminated, and wins the last round 60 to 40 |
| Borda Count                               | **Elena**                   | Ranked high on many ballots: 307 points                               |
| Approval Voting                           | **Carmen**                  | Approved by 45 voters                                                 |
| Condorcet                                 | **Dev**                     | Beats each rival head to head, despite having no first choices        |
| Single Transferable Vote (2 seats)        | **Alice, Felix**            | Each reaches the quota of 34                                          |
| Additional Member System (2 + 2 seats)    | **Bruno, Felix, Elena, Carmen** | Bruno and Felix win constituencies; Elena and Carmen top up their parties |

The systems ask for different kinds of ballot, so each voter's preferences are
filled in like this:

- First Past the Post: their first choice.
- Two-Round System: their first choice, then whichever finalist they rank higher.
- Ranked systems: the full order.
- Approval Voting: the number of candidates shown in the last column.
- Additional Member System: their first choice, plus that candidate's party. Each
  party's list is its two candidates in alphabetical order.

## Ties

Ties are broken alphabetically by name, ignoring case. The earlier name wins the
seat or runoff place, or avoids elimination. This applies to:

- Two-Round System: places in the runoff
- Ranked-Choice Voting: eliminations and the final round
- Single Transferable Vote: eliminations and the order of election
- Additional Member System: constituency seats (by candidate) and list seats (by
  party)

The results say when a tie was broken this way. First Past the Post, Borda Count,
Approval Voting, Condorcet and a tied runoff report every tied candidate as a
winner instead.

## Installation

votervis requires Python 3.9 or newer. To install it, follow these steps:

1. Clone the repository

   ```bash
   git clone https://github.com/bmoneill/votervis.git
   ```

2. Navigate to the project directory

   ```bash
   cd votervis
   ```

3. Install the required dependencies using pip (optionally using a venv):

   ```bash
   pip install -r requirements.txt
   ```

4. Run the program using the command:

   ```bash
   python -m votervis
   ```

Alternatively, run `pip install .` in the project directory to install the
`votervis` command, which starts the program from any directory.

## License

Copyright (c) 2026 Ben O'Neill <ben@oneill.sh>. This work is released under
the terms of the MIT License. See [LICENSE](LICENSE) for the license terms.

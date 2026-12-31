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

## To-Do

- Implement a GUI for easier interaction.
- Implement additional voting systems
- Add support for JSON import/export of candidates and ballots

## License

Copyright (c) 2026 Ben O'Neill <ben@oneill.sh>. This work is released under
the terms of the MIT License. See [LICENSE](LICENSE) for the license terms.

import argparse

from votervis.cli import run_cli


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="votervis",
        description="Simulate elections using different electoral systems."
    )
    parser.parse_args()
    run_cli()

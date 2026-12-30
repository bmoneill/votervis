#!/usr/bin/env python3
import argparse

from cli import run_cli


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulate elections using different electoral systems."
    )
    parser.parse_args()
    run_cli()


if __name__ == "__main__":
    main()

"""Collect repeat-booking evidence passages from Urban Company shareholder letters."""

import argparse
import logging
from pathlib import Path

if __package__:
    from .ir_common import ROOT, add_common_args, collect
else:
    from ir_common import ROOT, add_common_args, collect

DEFAULT_OUTPUT = ROOT / "data" / "raw" / "shareholder_letters.jsonl"
SOURCE_TYPE = "shareholder_letter"


def parse_args() -> argparse.Namespace:
    """Parse command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    add_common_args(parser)
    return parser.parse_args()


def main() -> None:
    """Run the shareholder-letter collector from the command line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    collect(
        source_type=SOURCE_TYPE,
        output=args.output,
        index_url=args.index_url,
        delay=args.delay,
        context_sentences=args.context_sentences,
        max_documents=args.max_documents,
    )


if __name__ == "__main__":
    main()

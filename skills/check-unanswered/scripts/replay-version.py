#!/usr/bin/env python3
"""Export one version JSON document for coding-policy's offline Jev replay."""

import argparse
import json
import runpy
from pathlib import Path

_live = runpy.run_path(str(Path(__file__).with_name("check-unanswered.py")))
MODEL = _live["MODEL"]
QUESTION = _live["QUESTION"]
evidence = _live["evidence"]
request_size = _live["request_size"]
sampled = _live["sampled"]


def version(name):
    # The replay format has fixed actions. Partition the live audit sample
    # into its sampled and unsampled arms before handing cases to the replayer.
    actions = dict(_live["ACTIONS"])
    if name == "sampled":
        actions["addressed_inline"] = "claude"
    return {
        "model": MODEL,
        "question": QUESTION,
        "long_context": True,
        "min_confidence": _live["MIN_SILENT_CONFIDENCE"],
        "actions": actions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=("live", "unsampled", "sampled"))
    args = parser.parse_args()
    print(json.dumps(version(args.version)))


if __name__ == "__main__":
    main()

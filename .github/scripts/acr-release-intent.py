#!/usr/bin/env python3
"""Request both publishers on an explicit ACR bump with a matching Tessl version."""

import json
import os
import re
import subprocess


def version(commit):
    ref = f"{commit}:agent-plugin.yaml"
    manifest = subprocess.check_output(["git", "show", ref], text=True)
    fields = re.findall(
        r"""^(?:version|'version'|"version")[ \t]*:[ \t]*(.*)$""", manifest, re.MULTILINE
    )
    # Use the top-level numeric scalar format Tessl can also stamp.
    match = (
        re.fullmatch(r"""(['"]?)([0-9]+\.[0-9]+\.[0-9]+)\1[ \t]*(?:#.*)?""", fields[0])
        if len(fields) == 1
        else None
    )
    if match is None:
        raise SystemExit(f"{ref} must declare one top-level numeric version")
    return tuple(map(int, match[2].split(".")))


def main():
    before = version(os.environ["BEFORE"])
    source = os.environ["SOURCE_COMMIT"]
    current = version(source)
    if current < before:
        raise SystemExit("ACR release version must increase, not decrease")
    if current > before:
        ref = f"{source}:.tessl-plugin/plugin.json"
        plugin = json.loads(subprocess.check_output(["git", "show", ref], text=True))
        expected = ".".join(map(str, current))
        if plugin.get("version") != expected:
            raise SystemExit(f"{ref} version must match ACR {expected}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"requested={str(current > before).lower()}", file=output)


if __name__ == "__main__":
    main()

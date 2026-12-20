#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Symbol-level port audit.

Reference tree (phytium-7.3) vs pristine upstream (pristine/linux-7.3) gives the
set of Kconfig symbols the port adds.  Splitting that set by whether the symbol
also exists in the official Phytium 6.6 tree yields:

  phytium symbols  - must be selectable in the new trees
  vendor symbols   - must be absent (GXDE/Zhaoxin/... patches we exclude)

Usage: audit_symbols.py <new-tree> [<new-tree2> ...]
"""
import os
import re
import subprocess
import sys

BASE = os.environ.get("PHYTIUM_BASE", "/home/yui/kernel-build")
REF = os.environ.get("PHYTIUM_REF", f"{BASE}/phytium-7.3")
UP = os.environ.get("PRISTINE_REF", f"{BASE}/pristine/linux-7.3")
SIX6 = os.environ.get("SIX6_TREE", "/home/yui/phytium-kernel-build/src")

CFG = re.compile(r"^\s*(?:menu)?config\s+([A-Za-z0-9_]+)")


def symbols(root):
    out = set()
    d = subprocess.run(["grep", "-rhoE", r"^[[:space:]]*(menu)?config[[:space:]]+[A-Za-z0-9_]+",
                        root, "--include=Kconfig*"], capture_output=True, text=True).stdout
    for line in d.splitlines():
        m = CFG.search(line.split(":", 1)[-1])
        if m:
            out.add(m.group(1))
    return out


def main():
    ref, up, six = symbols(REF), symbols(UP), symbols(SIX6)
    # an empty set means the tree is missing, which would silently pass every check
    for name, path, syms in (("reference tree", REF, ref), ("pristine tree", UP, up),
                             ("6.6 oracle", SIX6, six)):
        if not syms:
            sys.exit(f"{name} has no Kconfig symbols: {path}")
    added = ref - up
    phy = sorted(s for s in added if s in six)
    vendor = sorted(s for s in added if s not in six)
    print(f"port-added symbols: {len(added)}  ({len(phy)} also in 6.6, {len(vendor)} vendor-only)")

    for target in sys.argv[1:]:
        have = symbols(target)
        if not have:
            sys.exit(f"target tree has no Kconfig symbols: {target}")
        missing = [s for s in phy if s not in have]
        leaked = [s for s in vendor if s in have]
        print(f"\n== {target}")
        print(f"  phytium symbols missing: {len(missing)}")
        for s in missing:
            print(f"    - {s}")
        print(f"  vendor symbols leaked: {len(leaked)}")
        for s in leaked:
            print(f"    + {s}")


if __name__ == "__main__":
    main()

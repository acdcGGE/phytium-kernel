#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Drop dangling references a filtered port may leave behind.

The port patch keeps whole Kconfig/Makefile hunks, so a vendor line can ride in
next to a Phytium one (e.g. drivers/net/ethernet/guangruntong).  Sourcing a
missing Kconfig is a hard build error, so remove any line that points at a path
which does not exist in this tree.
"""
import os
import re
import sys

root = sys.argv[1]
targets = [os.path.join(dp, f) for dp, _, fs in os.walk(root)
           for f in fs if f in ("Kconfig", "Makefile") or f.startswith("Kconfig.")]
# The patch listing the touched files normally lives in the port set dir.
# PHYTIUM_PORT_PATCH lets a standalone patch bundle point at its own copy.
PORT_PATCH = os.environ.get("PHYTIUM_PORT_PATCH") or os.path.join(
    os.environ.get("PHYTIUM_PORT_SET") or
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "phytium-port"),
    "port-modified-full.patch")
# only rewrite files the port actually touched
touched = set()
with open(PORT_PATCH) as fh:
    for line in fh:
        if line.startswith("+++ b/"):
            touched.add(line[6:].strip())

VENDOR = re.compile(r"guangruntong|NET_VENDOR_GRT|motorcomm", re.I)
PHY = re.compile(r"phytium|phytmac|phytnet", re.I)
pat_src = re.compile(r'^\s*(?:source|rsource)\s+"([^"\s]+)"\s*$')
pat_obj = re.compile(r"^\s*obj-\S*\s*[:+]?=\s*([^\s]+/)")

removed = []
warnings = []
for path in targets:
    rel = os.path.relpath(path, root)
    if rel not in touched:
        continue
    out, changed = [], False
    for line in open(path, errors="replace"):
        m = pat_src.match(line) or pat_obj.match(line)
        if m:
            ref = m.group(1)
            if "$" not in ref:
                if pat_obj.match(line):
                    # kbuild obj- refs are relative to this Makefile's directory
                    full = os.path.normpath(os.path.join(os.path.dirname(path), ref))
                else:
                    full = os.path.normpath(os.path.join(os.path.dirname(path), ref)) \
                        if ref.startswith(("../", "./")) else os.path.join(root, ref)
                if not os.path.exists(full):
                    if PHY.search(line):
                        warnings.append(f"{rel}: {line.strip()}")
                    else:
                        # every other dangling ref can only come from a vendor
                        # line that rode in beside a Phytium one
                        changed = True
                        removed.append(f"{rel}: {line.strip()}")
                        continue
        out.append(line)
    if changed:
        with open(path, "w") as fh:
            fh.writelines(out)

for r in removed:
    print(f"  dropped vendor ref -> {r}")
for w in warnings:
    print(f"  WARNING phytium ref missing -> {w}")
print(f"cleanup: {len(removed)} vendor refs removed, {len(warnings)} phytium refs missing")

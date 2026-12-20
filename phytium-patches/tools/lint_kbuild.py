#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Static kbuild lint: catch 'no rule to make target X.o' before a 20 minute build.

Every `obj-*(...) += X.o` (and every X.o inside an `X-objs`/`X-y` list) needs
either X.c next to the Makefile or its own X-objs definition.  A filtered port
that drops one hunk of a Makefile loses exactly those lines, so this is the
cheap way to find the gap.

Usage: lint_kbuild.py <tree>
"""
import os
import re
import sys

root = sys.argv[1]
OBJ = re.compile(r"^\s*(?:obj|lib)-\S*\s*[:+]?=\s*(.*)$")
OBJS = re.compile(r"^\s*(?!obj-|lib-)([A-Za-z0-9_.-]+)-(?:objs|y)\s*[:+]?=\s*(.*)$")
ITEM = re.compile(r"(?<![\w$/.()-])([A-Za-z0-9_.-]+\.o)")

problems = []
for dp, dirs, files in os.walk(root):
    dirs[:] = [d for d in dirs if d not in (".git", "Documentation", "scripts")]
    if "Makefile" not in files:
        continue
    rel_top = os.path.relpath(dp, root).split(os.sep)[0]
    if rel_top in ("arch", "Documentation"):
        continue            # arch Makefiles resolve objects via $(srctree)/...
    mf = os.path.join(dp, "Makefile")
    text = open(mf, errors="replace").read().splitlines()
    defs = set()
    for line in text:
        m = OBJS.match(line)
        if m:
            defs.add(m.group(1))
    refs = set()
    for line in text:
        if OBJS.match(line):
            continue
        m = OBJ.match(line)
        if not m:
            continue
        for tok in ITEM.findall(m.group(1)):
            if "$" in tok:                # $(obj)/, $(srctree)/... resolve elsewhere
                continue
            refs.add(tok[:-2])            # strip .o
        if "$(MM)" in m.group(1) or "built-in.a" in m.group(1):
            continue
    for name in sorted(refs):
        if name in ("built-in",):
            continue
        base = os.path.basename(name)
        d = os.path.join(dp, os.path.dirname(name))
        if os.path.dirname(name) and os.path.isdir(d):
            continue        # obj-y += subdir/ style reference
        if any(os.path.exists(os.path.join(d, base + ext))
               for ext in (".c", ".S", ".s", ".cpp")):
            continue
        if base in defs:
            continue
        problems.append(f"{os.path.relpath(mf, root)}: {name}.o has no source and no {base}-objs")
    # multi-file module members
    for line in text:
        m = OBJS.match(line)
        if not m:
            continue
        for tok in ITEM.findall(m.group(2)):
            if "$" in tok:
                continue
            stem = tok[:-2]
            if not any(os.path.exists(os.path.join(dp, stem + ext))
                       for ext in (".c", ".S", ".s", ".cpp")):
                problems.append(f"{os.path.relpath(mf, root)}: {m.group(1)}-objs lists {tok} but no {stem}.c")

for p in problems:
    print("  " + p)
print(f"kbuild lint {root}: {len(problems)} problems")

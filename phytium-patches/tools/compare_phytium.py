#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compare Phytium feature coverage: official vendor 6.6 tree vs a ported tree.

Dimensions
  1. Phytium-named source files (path keyword)
  2. Files carrying Phytium identifiers (content scan) -- catches vendor edits
     inside otherwise upstream files (acpi_apd.c, spi-nor/core.c, cputype.h ...)
  3. Kconfig symbols defined in Phytium Kconfig files
  4. ACPI HID (PHYTxxxx) and DT compatible strings
  5. Which of those symbols are actually enabled in the target .config

Build artefacts and generated headers are excluded, so the script can be run
against a tree that has already been compiled.

Usage:
  compare_phytium.py --vendor <official-6.6-tree> --target <ported-tree>
"""
import argparse
import os
import re
import sys

PATH_KW = re.compile(
    r"phyt|ftd330|ftdc|pmdk|usb_tcm|noc_devfreq|fthpe|smpi|ixpic|ixic|"
    r"ftic|fgm|ftgm|kylin|pe220|hda_phytium", re.I)
CONTENT_KW = re.compile(
    rb"phytium|PHYT[0-9A-F]{4}|ftd330|pmdk|usb_tcm|noc_devfreq|fthpe|"
    rb"cdns,phytium|phyt800[0-9]|PHYTIUM", re.I)
# Cheap C-level prefilter: skip the regex engine for files with no Phytium
# identifier at all.  Every CONTENT_KW alternative contains one of these.
PREFILTER = (b"phyt", b"ftd330", b"pmdk", b"usb_tcm", b"noc_devfreq", b"fthpe")
CONFIG_LINE = re.compile(r"^\s*(?:menu)?config\s+([A-Za-z0-9_]+)", re.M)
HID = re.compile(r"\bPHYT[0-9A-F]{4}\b")
COMPAT = re.compile(r'"((?:phytium|cdns,phytium|ftd)[A-Za-z0-9_,.\-]+)"')

SKIP_PREFIX = (
    "debian/", ".git/", "include/config/", "include/generated/",
    "arch/arm64/include/generated/", "__pycache__/", ".tmp_versions/",
)
SKIP_SUFFIX = (
    ".o", ".ko", ".cmd", ".dtb", ".dtbo", ".a", ".mod", ".so", ".pyc",
    ".tmp", ".d", ".symvers", ".bin", ".gz", ".xz", ".zst", ".orig", ".rej",
    ".patch", ".lex.c", ".tab.c", ".tab.h", ".mod.c", ".export.c",
)
SKIP_NAME = {
    "Module.symvers", "vmlinux", "System.map", "Image", "Image.gz",
    ".config", ".config.old", "modules.order", "modules.builtin",
    "modules.builtin.modinfo", "built-in.a", "compile_commands.json",
    "dtbs-list", "zconf.hash.c", "zconf.tab.c", "lexer.lex.c",
    "parser.tab.c", "parser.tab.h", ".scmversion", "modules.builtin.ranges",
    ".vmlinux.export.c", ".tmp_vmlinux.o",
}
TEXT_EXT = {
    ".c", ".h", ".S", ".s", ".dts", ".dtsi", ".yaml", ".yml", ".rst",
    ".txt", ".json", ".lds", ".pl", ".sh", ".py", ".rs", ".cfg",
}
TEXT_NAME = re.compile(r"^(Makefile.*|Kconfig.*|.*\.config|\.clang-format)$")


def usable(rel):
    if rel.startswith(SKIP_PREFIX):
        return False
    name = os.path.basename(rel)
    if name in SKIP_NAME or name.startswith(".") and name.endswith(".tmp"):
        return False
    return not rel.endswith(SKIP_SUFFIX)


def textish(rel):
    name = os.path.basename(rel)
    return os.path.splitext(name)[1] in TEXT_EXT or bool(TEXT_NAME.match(name))


def scan(root):
    out = {"paths": set(), "path_kw": set(), "content_kw": set(),
           "syms": {}, "hids": set(), "compats": set()}
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            rel = os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/")
            if not usable(rel):
                continue
            p = os.path.join(dp, f)
            out["paths"].add(rel)
            if PATH_KW.search(rel):
                out["path_kw"].add(rel)
            is_kconfig = os.path.basename(rel).startswith("Kconfig")
            if not textish(rel) and not is_kconfig:
                continue
            try:
                if os.path.getsize(p) > 4_000_000:
                    continue
                data = open(p, "rb").read()
            except OSError:
                continue
            if is_kconfig:
                for m in CONFIG_LINE.finditer(data.decode("utf-8", "replace")):
                    out["syms"].setdefault(m.group(1), set()).add(rel)
            low = data.lower()
            if not any(k in low for k in PREFILTER):
                continue
            if not CONTENT_KW.search(data):
                continue
            out["content_kw"].add(rel)
            text = data.decode("utf-8", "replace")
            out["hids"].update(HID.findall(text))
            out["compats"].update(COMPAT.findall(text))
    return out


def phy_syms(s):
    """Symbols that are Phytium-related: either named like one, or declared
    inside a Phytium Kconfig file."""
    return {k for k, paths in s["syms"].items()
            if PATH_KW.search(k) or any(PATH_KW.search(p) for p in paths)}


def section(title, only_a, only_b, limit=40):
    print(f"\n=== {title} ===")
    print(f"  vendor-only: {len(only_a)}   target-only: {len(only_b)}")
    for x in sorted(only_a)[:limit]:
        print(f"    - {x}")
    if len(only_a) > limit:
        print(f"    ... ({len(only_a) - limit} more)")
    for x in sorted(only_b)[:10]:
        print(f"    + {x}")
    if len(only_b) > 10:
        print(f"    ... ({len(only_b) - 10} more)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vendor", required=True, help="official Phytium 6.6 tree")
    ap.add_argument("--target", required=True, help="ported tree to audit")
    ap.add_argument("--limit", type=int, default=40)
    a = ap.parse_args()
    for p in (a.vendor, a.target):
        if not os.path.isdir(p):
            sys.exit(f"not a directory: {p}")

    print(f"vendor = {a.vendor}")
    print(f"target = {a.target}")
    A, T = scan(a.vendor), scan(a.target)
    print(f"source files scanned: vendor {len(A['paths'])}  target {len(T['paths'])}")

    section("1. Phytium-named files (path keyword)",
            A["path_kw"] - T["path_kw"], T["path_kw"] - A["path_kw"], a.limit)

    # For vendor files carrying Phytium identifiers, distinguish "the file was
    # renamed upstream" from "the same file exists but lost its Phytium hooks".
    same_missing, gone = [], []
    for rel in sorted(A["content_kw"] - T["content_kw"]):
        (same_missing if rel in T["paths"] else gone).append(rel)
    print("\n=== 2. Files carrying Phytium identifiers ===")
    print(f"  vendor {len(A['content_kw'])}   target {len(T['content_kw'])}")
    print(f"  same path exists in target but no Phytium identifier: {len(same_missing)}")
    for x in same_missing[:a.limit]:
        print(f"    ! {x}")
    print(f"  path absent in target (upstream rename/version difference): {len(gone)}")
    for x in gone[:15]:
        print(f"    ? {x}")
    print("  target-only identifier hits (first 15):")
    for x in sorted(T["content_kw"] - A["content_kw"])[:15]:
        print(f"    + {x}")

    SA, ST = phy_syms(A), phy_syms(T)
    section("3. Phytium Kconfig symbols", SA - ST, ST - SA, a.limit)

    section("4. ACPI HID (PHYTxxxx)", A["hids"] - T["hids"], T["hids"] - A["hids"], a.limit)
    section("5. Phytium DT compatible strings",
            A["compats"] - T["compats"], T["compats"] - A["compats"], a.limit)

    cfg = os.path.join(a.target, ".config")
    if os.path.exists(cfg):
        conf = dict()
        for line in open(cfg, errors="replace"):
            line = line.strip()
            if line.startswith("CONFIG_") and "=" in line:
                k, v = line.split("=", 1)
                conf[k[7:]] = v.strip('"')
        enabled = sorted(s for s in SA & ST if conf.get(s) in ("y", "m"))
        off = sorted(s for s in SA & ST if conf.get(s) not in ("y", "m"))
        print("\n=== 6. Target .config coverage of shared Phytium symbols ===")
        print(f"  enabled (y/m): {len(enabled)}   not enabled: {len(off)}")
        print("  -- enabled --")
        for s in enabled:
            print(f"    = {s}={conf[s]}")
        print("  -- not enabled --")
        for s in off:
            print(f"    . {s} ({conf.get(s, 'unset')})")
    else:
        print("\n=== 6. no .config in target, skipped ===")


if __name__ == "__main__":
    main()

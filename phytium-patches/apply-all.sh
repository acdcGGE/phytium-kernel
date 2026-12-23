#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Apply the complete Phytium patch set onto a pristine linux-7.3.x / linux-7.4 tree.
#   usage: apply-all.sh <clean-linux-tree>
set -euo pipefail

DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
TREE=${1:-}
if [ -z "$TREE" ] || [ ! -d "$TREE" ]; then
    echo "usage: $0 <clean linux-7.3.x|7.4 tree>" >&2
    exit 2
fi
cd "$TREE"

VERSION=$(awk -F' = ' '/^VERSION = /{print $2}' Makefile)
PATCHLEVEL=$(awk -F' = ' '/^PATCHLEVEL = /{print $2}' Makefile)
SUBLEVEL=$(awk -F' = ' '/^SUBLEVEL = /{print $2}' Makefile)

PATCHES=()
if [ "$VERSION" = "7" ] && [ "$PATCHLEVEL" = "3" ]; then
    CFG="$DIR/config-7.3.3"
    PATCHES=(
        "$DIR/01-ported-sources.patch"
        "$DIR/02-kconfig-makefile-hunks.patch"
        "$DIR/03-acpi-hotplug-cpu-fix.patch"
        "$DIR/04-phytium-7.3.1.backport.patch"
        "$DIR/05-7.4-adaptation-replay.patch"
        "$DIR/06-upstream-hooks-completion.patch"
        "$DIR/07-docs-configs-usb-tcm.patch"
        "$DIR/08-warning-fixes.patch"
        "$DIR/09-v3.5-gap-completion.patch"
    )
elif [ "$VERSION" = "7" ] && [ "$PATCHLEVEL" = "4" ]; then
    CFG="$DIR/config-7.4"
    for p in "$DIR"/7.4/[0-9][0-9]-*.patch; do
        [ -e "$p" ] || continue
        PATCHES+=("$p")
    done
    if [ "${#PATCHES[@]}" -eq 0 ]; then
        echo "error: no linux-7.4 patches found under $DIR/7.4" >&2
        exit 2
    fi
else
    echo "error: target is not a linux-7.3.x or linux-7.4 tree: $TREE (${VERSION}.${PATCHLEVEL})" >&2
    exit 2
fi

[ -f "$CFG" ] || { echo "error: missing config: $CFG" >&2; exit 2; }

for p in "${PATCHES[@]}"; do
    echo "== applying $(basename "$p")"
    patch -p1 --no-backup-if-mismatch -f -F0 -i "$p" >/dev/null
done

if find . -name '*.rej' -print -quit | grep -q .; then
    echo "error: rejects left behind" >&2
    exit 1
fi

cp "$CFG" .config
make olddefconfig >/dev/null
echo "APPLY_DONE $(make kernelrelease 2>/dev/null) @ $TREE"

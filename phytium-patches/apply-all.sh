#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Apply the complete Phytium patch set onto a pristine linux-7.3.x tree.
#   usage: apply-all.sh <clean-linux-tree>
set -euo pipefail

DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
TREE=${1:-}
if [ -z "$TREE" ] || [ ! -d "$TREE" ]; then
    echo "usage: $0 <clean linux-7.3.x tree>" >&2
    exit 2
fi
cd "$TREE"
if ! grep -qE '^VERSION = 7$' Makefile || ! grep -qE '^PATCHLEVEL = 3$' Makefile ||
   ! grep -qE '^SUBLEVEL = [0-9]+$' Makefile; then
    echo "error: target is not a linux-7.3.x tree: $TREE" >&2
    exit 2
fi

for p in 01-ported-sources.patch \
         02-kconfig-makefile-hunks.patch \
         03-acpi-hotplug-cpu-fix.patch \
         04-phytium-7.3.1.backport.patch \
         05-7.4-adaptation-replay.patch \
         06-upstream-hooks-completion.patch \
         07-docs-configs-usb-tcm.patch \
         08-warning-fixes.patch; do
    echo "== applying $p"
    patch -p1 --no-backup-if-mismatch -f -F0 -i "$DIR/$p" >/dev/null
done

if find . -name '*.rej' -print -quit | grep -q .; then
    echo "error: rejects left behind" >&2
    exit 1
fi

cp "$DIR/config-7.3.3" .config
make olddefconfig >/dev/null
echo "APPLY_DONE $(make kernelrelease 2>/dev/null) @ $TREE"

#!/usr/bin/env bash
# 打内核 deb 包：对 7.3.x/7.4 源码树应用 phytium-patches（如尚未应用），
# 使用冻结配置编译并执行 make bindeb-pkg，最后把 deb/changes/buildinfo 收集到输出目录。
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

usage() {
	cat <<'EOF'
用法: build-kernel-deb.sh [选项] <kernel-src-dir>

选项:
  -o, --out DIR          输出目录（默认: 当前目录下 deb-out）
  -j, --jobs N           并行编译线程数（默认: nproc）
      --no-apply         不执行 apply-all.sh（源码树已打过补丁时使用）
      --pkg-version VER  传给 KDEB_PKGVERSION 的 Debian 版本（默认由内核打包脚本生成）
  -n, --dry-run          只打印将执行的命令，不实际执行
  -h, --help             显示本帮助

环境变量:
  PHYTIUM_PATCH_DIR      phytium-patches 目录（默认自动查找脚本所在目录或 /home/yui/Documents/phytium-patches）

示例:
  # 干净 7.3.10/7.4 源码树：自动打补丁 + 编译 + 打包
  ./build-kernel-deb.sh -o ~/deb-out ~/linux-7.4

  # 已打过补丁的源码树：跳过补丁，直接编译打包
  ./build-kernel-deb.sh --no-apply -j 8 ~/linux-7.4
EOF
}

die() { echo "错误: $*" >&2; exit 1; }
log() { echo "==> $*"; }

find_patch_dir() {
	local d
	for d in "${PHYTIUM_PATCH_DIR:-}" "$SCRIPT_DIR" "$SCRIPT_DIR/phytium-patches" \
		"/home/yui/Documents/phytium-patches"; do
		if [ -n "$d" ] && [ -f "$d/apply-all.sh" ] && \
		   { [ -f "$d/config-7.3.3" ] || [ -f "$d/config-7.4" ]; }; then
			(cd -- "$d" && pwd)
			return 0
		fi
	done
	return 1
}

SRC=""
OUT=""
JOBS="$(nproc)"
APPLY=1
DRY_RUN=0
PKG_VERSION=""

while [ $# -gt 0 ]; do
	case "$1" in
	-o|--out)
		[ $# -ge 2 ] || die "$1 需要参数"
		OUT="$2"; shift 2 ;;
	-j|--jobs)
		[ $# -ge 2 ] || die "$1 需要参数"
		JOBS="$2"; shift 2 ;;
	--no-apply)
		APPLY=0; shift ;;
	--pkg-version)
		[ $# -ge 2 ] || die "$1 需要参数"
		PKG_VERSION="$2"; shift 2 ;;
	-n|--dry-run)
		DRY_RUN=1; shift ;;
	-h|--help)
		usage; exit 0 ;;
	-*)
		echo "未知选项: $1" >&2; usage; exit 2 ;;
	*)
		if [ -z "$SRC" ]; then
			SRC="$1"; shift
		else
			die "多余参数: $1"
		fi ;;
	esac
done

[ -n "$SRC" ] || { usage; exit 2; }
[ -d "$SRC" ] || die "源码目录不存在: $SRC"
SRC=$(cd -- "$SRC" && pwd)
[ -f "$SRC/Makefile" ] || die "不是内核源码树（缺少 Makefile）: $SRC"

KVER=$(awk -F' = ' '/^VERSION = /{print $2}' "$SRC/Makefile")
KPATCH=$(awk -F' = ' '/^PATCHLEVEL = /{print $2}' "$SRC/Makefile")
if [ "$KVER" = "7" ] && [ "$KPATCH" = "3" ]; then
	CFG_NAME=config-7.3.3
elif [ "$KVER" = "7" ] && [ "$KPATCH" = "4" ]; then
	CFG_NAME=config-7.4
else
	die "仅支持 7.3.x/7.4 内核，当前为 ${KVER}.${KPATCH}.x"
fi

PATCH_DIR=$(find_patch_dir) || die "找不到 phytium-patches 目录（需要 apply-all.sh 和对应 config-7.3.3/config-7.4）"
[ -f "$PATCH_DIR/$CFG_NAME" ] || die "缺少配置文件: $PATCH_DIR/$CFG_NAME"

# Rust 工具链环境（7.4 启用 CONFIG_RUST）：仅在未显式设置时自动探测
if [ -z "${RUST_LIB_SRC:-}" ]; then
	for d in /usr/lib/rustlib/src/rust/library "$HOME/.local/rustroot/usr/lib/rustlib/src/rust/library"; do
		if [ -f "$d/core/src/lib.rs" ]; then
			export RUST_LIB_SRC="$d"
			break
		fi
	done
fi
if [ -z "${LIBCLANG_PATH:-}" ] && ls /usr/lib/llvm-19/lib/libclang*.so* >/dev/null 2>&1; then
	export LIBCLANG_PATH=/usr/lib/llvm-19/lib
fi
OUT=${OUT:-"$PWD/deb-out"}
if [ "$DRY_RUN" -eq 0 ]; then
	mkdir -p "$OUT"
	OUT=$(cd -- "$OUT" && pwd)
fi

for t in make dpkg-deb fakeroot dpkg-buildpackage; do
	command -v "$t" >/dev/null 2>&1 || die "缺少打包依赖命令: $t"
done

run() {
	echo "+ $*"
	if [ "$DRY_RUN" -eq 0 ]; then
		"$@"
	fi
}

# 1. 补丁
if [ "$APPLY" -eq 1 ]; then
	if [ -f "$SRC/drivers/i2c/busses/i2c-phytium-mix.c" ]; then
		log "检测到源码树已应用飞腾补丁，跳过 apply-all.sh"
	else
		log "应用飞腾补丁: $PATCH_DIR/apply-all.sh"
		run bash "$PATCH_DIR/apply-all.sh" "$SRC"
	fi
else
	log "按 --no-apply 跳过补丁应用"
fi

# 2. 配置
if [ ! -f "$SRC/.config" ]; then
	log "复制冻结配置 $CFG_NAME 并执行 olddefconfig"
	run cp "$PATCH_DIR/$CFG_NAME" "$SRC/.config"
fi
run make -C "$SRC" olddefconfig

KREL=$(make -C "$SRC" -s LOCALVERSION= kernelrelease)
log "内核版本: $KREL"

# 3. 编译并打 deb 包
PARENT=$(dirname -- "$SRC")
STAMP=$(mktemp)
trap 'rm -f "$STAMP"' EXIT
if [ "$DRY_RUN" -eq 0 ]; then
	touch "$STAMP"
	sleep 1
fi

MAKE_ARGS=(-C "$SRC" LOCALVERSION= -j"$JOBS")
if [ -n "$PKG_VERSION" ]; then
	MAKE_ARGS+=(KDEB_PKGVERSION="$PKG_VERSION")
fi
log "执行 make bindeb-pkg（线程: $JOBS）"
run make "${MAKE_ARGS[@]}" bindeb-pkg

# 4. 收集产物
if [ "$DRY_RUN" -eq 1 ]; then
	log "dry-run 完成；实际产物将收集到: $OUT"
	exit 0
fi

shopt -s nullglob
FOUND=0
while IFS= read -r -d '' f; do
	dst="$OUT/$(basename -- "$f")"
	if [ "$f" != "$dst" ]; then
		mv -f -- "$f" "$dst"
	fi
	echo "  $dst"
	FOUND=$((FOUND + 1))
done < <(find "$PARENT" -maxdepth 1 -type f \
	\( -name 'linux-image-*.deb' -o -name 'linux-headers-*.deb' \
	   -o -name 'linux-libc-dev*.deb' -o -name 'linux-*.changes' \
	   -o -name 'linux-*.buildinfo' \) -newer "$STAMP" -print0)

if [ "$FOUND" -eq 0 ]; then
	die "未在 $PARENT 找到新生成的 deb 包"
fi

log "打包完成，产物位于: $OUT"
ls -lh "$OUT"/*.deb

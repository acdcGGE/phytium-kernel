# phytium-kernel
包含phytium自己维护的内核和打了phytium驱动的主线内核

## 一键构建 6.6 内核 deb 包
`build-6.6.sh` 从 Gitee 拉取 `phytium_embedded/phytium-linux-kernel` 最新源码（默认分支 `linux-6.6`，
当前 6.6.133 / SDK v3.5），交叉编译内核并打成 Debian 安装包。

```bash
chmod +x build-6.6.sh
./build-6.6.sh --install-deps    # 首次：安装编译依赖（需要 sudo）
./build-6.6.sh                   # 默认：linux-6.6 最新 -> arm64 -> phytium_defconfig
./build-6.6.sh --dry-run         # 只检查环境并打印构建计划，不编译
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `-r`, `--ref REF` | 指定 tag / 分支 / commit（如 `kernel-6.6_v3.5`）；默认取 gitee 默认分支最新提交 |
| `-d`, `--defconfig NAME` | 指定配置；若给的是 `*.config` 片段，则叠加到自动探测的完整 defconfig 上 |
| `--fragment FILE` | 追加配置片段，可多次指定 |
| `-j`, `--jobs N` | 并行编译路数，默认 `nproc` |
| `-w`, `--work DIR` | 工作目录，默认 `~/phytium-kernel-build` |
| `-o`, `--out DIR` | 产物目录，默认 `<work>/debs` |
| `-l`, `--localver STR` | 追加内核本地版本号 |
| `--with-headers` | 强制开启 `CONFIG_MODULES`，确保产出 `linux-headers` 包 |
| `--full-pkg` | 额外产出 `linux-source` / `linux-libc-dev` 包 |
| `--clean` | 配置前执行 `make mrproper` 清理旧构建 |
| `--no-pull` | 源码目录已存在时不拉取更新 |
| `--deep` | 完整克隆历史（默认浅克隆 depth=1） |
| `--dry-run` | 只检查环境并打印计划，不编译 |

产物与安装：

```bash
ls ~/phytium-kernel-build/debs/          # linux-image-*.deb / linux-headers-*.deb
sudo dpkg -i ~/phytium-kernel-build/debs/linux-image-*.deb
```

说明：

- 编译耗时通常 30 分钟 ~ 2 小时，需要 20GB+ 磁盘空间；deb 打包走 fakeroot，不需要 root，
  只有 `--install-deps` 需要 sudo。
- 在 x86_64 主机上自动使用 `aarch64-linux-gnu-` 交叉编译，在 aarch64 主机上为原生编译。
- 重复执行时只浅拉取目标分支并强制对齐远端最新提交，不做 `--tags` 全量拉取；
  同步完成后会校验本地 HEAD 与 gitee 分支最新 SHA，不一致时给出告警。
- 构建日志输出到 `<work>/build-<时间戳>.log`。

## 飞腾 7.3.x / 7.4 补丁集
`phytium-patches/` 收录两套补丁（v3.5 基线）：

- **7.3 系列**（根目录 `01`–`09` + `config-7.3.3`）：把主线 `linux-7.3.10` 变成 `7.3.10-phytium`；
- **7.4 系列**（`7.4/01`、`7.4/02` + `config-7.4`）：把主线 `linux-7.4` 变成 `7.4.0-phytium`（含 Rust / Android Binder 与 v3.5 缺口回补）。

`apply-all.sh` 按目标树内核版本自动选择对应系列与配置，同时附带 `build-kernel-deb.sh` 打包脚本与审计工具；用法见 `phytium-patches/README.md`。

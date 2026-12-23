# phytium-patches —— 飞腾 7.3.x（7.3.10）/ 7.4 补丁全集（SDK v3.5 基线）

生成日期：2026-12-20；2026-12-23 增加 linux-7.4 系列与 v3.5 缺口回补。
本目录同时维护两套可复现补丁：

- **7.3 系列**（根目录 `01`–`09` + `config-7.3.3`）：把主线 `linux-7.3.10` 变成 `7.3.10-phytium`；
- **7.4 系列**（`7.4/01`、`7.4/02` + `config-7.4`）：把主线 `linux-7.4` 变成 `7.4-phytium`。

`apply-all.sh` 会根据目标树 `Makefile` 的 `PATCHLEVEL` 自动选择对应系列与配置。

本版以 gitee 官方 `phytium-linux-kernel/tree/linux-6.6` 最新快照（SDK v3.5，commit `c28f9dbd8`，6.6.133）
为 oracle，把 7.3.10 移植基线整体升级到 v3.5，并完成 7.3 API 适配、编译 warning 清零与端到端验证。

## 一键复现

```bash
tar -xf linux-7.3.10.tar.xz
bash phytium-patches/apply-all.sh linux-7.3.10

cd linux-7.3.10
make -j$(nproc)
```

`apply-all.sh` 要求目标树是 `linux-7.3.x` 或 `linux-7.4`（自动识别 `VERSION/PATCHLEVEL`）。
以 `patch -p1 -f -F0` 应用对应系列补丁，检查 `.rej`，然后复制对应配置（`config-7.3.3` / `config-7.4`）
为 `.config` 并执行 `make olddefconfig`；不写 `/boot`、不打包、不重启。
验证基线：`linux-7.3.10` → `7.3.10-phytium`，`linux-7.4` → `7.4.0-phytium`。

### 7.4 内核复现（启用 Rust）

```bash
tar -xf linux-7.4.tar.xz
bash phytium-patches/apply-all.sh linux-7.4

cd linux-7.4
export RUST_LIB_SRC=/usr/lib/rustlib/src/rust/library   # 或 rust-src 解包路径
export LIBCLANG_PATH=/usr/lib/llvm-19/lib               # 建议 libclang 19，避免 bindgen 0.71 + libclang>=22 警告
make -j$(nproc) LOCALVERSION=           # 生成 deb 时务必清空 LOCALVERSION，版本为 7.4.0-phytium
```

Rust 工具链要求：`rustc`、`cargo`、`rustfmt`、`rustdoc`、`bindgen`，以及 `rust-src` 标准库源码
（`RUST_LIB_SRC` 指向含 `core/src/lib.rs` 的目录）。`build-kernel-deb.sh` 会在未显式设置时
自动探测 `/usr/lib/rustlib/src/rust/library`、`$HOME/.local/rustroot/...` 与 `/usr/lib/llvm-19/lib`。

### 打内核 deb 包

`build-kernel-deb.sh` 会自动判断源码树是否已打补丁（未打则调用 `apply-all.sh`），
确保 `.config` 已生成，执行 `make LOCALVERSION= bindeb-pkg`，并把新生成的
`linux-image` / `linux-headers` / `linux-libc-dev` deb（以及 `.changes` / `.buildinfo`）收集到输出目录。

```bash
# 干净 7.3.10 源码树：自动打补丁 + 编译 + 打包
./build-kernel-deb.sh -o ~/deb-out ~/linux-7.3.10

# 已打过补丁的源码树：跳过补丁直接打包
./build-kernel-deb.sh --no-apply -j 8 -o ~/deb-out ~/linux-7.3.10

# 指定 Debian 包版本（默认由内核脚本生成，含 git hash 和自增序号）
./build-kernel-deb.sh --no-apply --pkg-version 7.3.10-phytium-1 ~/linux-7.3.10

# 只预览命令
./build-kernel-deb.sh --dry-run ~/linux-7.3.10
```

脚本默认使用 `$(nproc)` 线程；依赖 `make`、`dpkg-deb`、`fakeroot`、`dpkg-buildpackage`。
`PHYTIUM_PATCH_DIR` 可指定 `phytium-patches` 目录（默认自动查找脚本所在目录）。

## 补丁清单（顺序不可调换）

| 编号 | 文件 | 文件数 | +行 / −行 | 内容 |
|---|---|---|---|---|
| 01 | `01-ported-sources.patch` | 318 | 155593 / 0 | 新增飞腾驱动 / DT binding 源码（v3.5 全量） |
| 02 | `02-kconfig-makefile-hunks.patch` | 93 | 735 / 2 | Kconfig / Makefile 接入（含 qspi-v2、mci-quirks、i2c mix 布局） |
| 03 | `03-acpi-hotplug-cpu-fix.patch` | 1 | 10 / 1 | FT-2000/4 arm64 启动修复（去掉 `CONFIG_ACPI_HOTPLUG_CPU`） |
| 04 | `04-phytium-7.3.1.backport.patch` | 20 | 5445 / 0 | 板级 DTS/DTB、`cdns,phytium-gem`、`phy.h force_mode` + motorcomm、ftd330 fbdev |
| 05 | `05-7.4-adaptation-replay.patch` | 56 | 2885 / 1 | 7.4 已合入但 7.3 线未追平的上游适配重放（RAS/CPER/GHES、SMMU、PCI 等） |
| 06 | `06-upstream-hooks-completion.patch` | 71 | 2455 / 168 | 上游子系统飞腾钩子补全 + 7.3.10 API 适配（ahci、its、scpi、macb、hda、cpuinfo 等） |
| 07 | `07-docs-configs-usb-tcm.patch` | 9 | 2288 / 0 | 文档 binding、`phytium_defconfig`、`phytium_*.config`、USB gadget TCM |
| 08 | `08-warning-fixes.patch` | 36 | 210 / 189 | 消除全部 C 编译 warning（`missing-prototypes` / `unused-function` / `unused-but-set-variable` / `empty-body`） |
| 09 | `09-v3.5-gap-completion.patch` | 6 | 703 / 0 | v3.5 缺口回补：`homo_remoteproc` 驱动/binding/Kconfig/Makefile、`include/linux/cpuhotplug.h` 的 `CPUHP_AP_HOMO_RPROC_STARTING`，以及 `sound/hda/core/stream.c` 的 WALLCLK `/15`、`/25` 钩子（7.3 与 7.4 均已包含） |
| — | `config-7.3.3` | — | 9580 行 | 冻结配置（7.3.10 生成；文件名沿用历史命名，7.3.x 共用） |

**01–07 覆盖 568 个文件；08 再覆盖其中 36 个文件；09 新增 2 文件并修改 4 文件；按补丁累计 +170324 / −361 行。**

### 7.4 专用补丁（`7.4/`）

| 编号 | 文件 | 文件数 | +行 / −行 | 内容 |
|---|---|---|---|---|
| 01 | `7.4/01-new-sources.patch` | 397 | 166852 / 0 | 相对干净 `linux-7.4` 的全部新增文件（飞腾驱动源码、DT binding、板级 DTS、defconfig、homo remoteproc 等） |
| 02 | `7.4/02-existing-files-integration.patch` | 177 | 3250 / 175 | 对 7.4 既有文件的集成与 7.4 API 适配（Kconfig/Makefile、arch/arm64、cpuhotplug、macb、MMC、DRM、HDA、docs、MAINTAINERS 等） |
| — | `config-7.4` | — | 9671 行 | 由 `config-7.3.3` 在 7.4 上 `olddefconfig` 迁移，并开启 `CONFIG_RUST=y`、`CONFIG_ANDROID_BINDER_IPC_RUST=y`、`CONFIG_HOMO_REMOTEPROC=y`、`ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"` |

`reference/` 为历史参考件，不参与复现；`tools/` 为审计脚本。

## v3.5 基线主要变化

- **新增 v3.5 文件**：`drivers/spi/spi-phytium-qspi-v2.c`、`drivers/mmc/host/phytium-mci-quirks.c`、
  `drivers/gpu/drm/phytium/phytium_ioctl.h`、`Documentation/devicetree/bindings/sound/phytium,pmdk-dp.yaml`、
  `Documentation/devicetree/bindings/spi/phytium,qspi-nor-v2.yaml`。
- **删除孤儿文件**：`drivers/gpu/drm/phytium_ftd330/ftd330_dc_pvric.c/.h`、
  `Documentation/devicetree/bindings/edac/phytium,pe220x-edac.yaml`（v3.5 已移除）。
- **跟随 v3.5 的 2 个 revert**：
  1. 移除 `pcie-phytium-ep` 的 EPC vnet 支持，`drivers/pci/endpoint/pci-epc-core.c`、`pci-ep-cfs.c`、
     `include/linux/pci-epc.h` 恢复为 7.3.10 主线版本；
  2. revert `pci_epf_vnet` 的 DMA 串行化改动。
  v3.5 defconfig 同样未启用 `CONFIG_VNET_VENDOR_PHYTIUM`，因此本 port 也禁用
  `VNET_VENDOR_PHYTIUM`（`PHYTIUM_PCI_EPF_VNET` / `PHYTIUM_PCI_RC_VNET` 随之取消），
  `pci_epf_vnet.c` 仍随补丁保留但不参与构建。
- **I2C 驱动布局切换**：v3.5 使用合并后的 `i2c-phytium-mix.c`（`i2c-phytium-core-objs := common.o mix.o`），
  旧移植树的 `i2c-phytium-master.c` 已删除；`i2c-phytium-slave.c` 按 v3.5 保留但不编译。
  这样 v3.5 的 `i2c-phytium-platform.c` 调用的 `i2c_phytium_configure_master` 可正常链接。
- **配置同步到 v3.5 defconfig**：`BT_RFCOMM=m` / `BT_RFCOMM_TTY=y`、`DMABUF_HEAPS_SYSTEM=y`、
  `DRM_AMD_DC_DCE=y`、`SPI_PHYTIUM_QSPI_V2` 保持关闭；新增 `CONFIG_ACPI_EC=y` ——
  7.3 主线把 `ACPI_EC` 变成可选配置（`depends on HAS_IOPORT`，arm64 已 select HAS_IOPORT 但默认关闭），
  而 v3.5 的 `ftd330` 面板背光直接调用 `ec_read()` / `ec_write()`，必须显式开启才能链接。
- **开启 Android Binder**：`CONFIG_ANDROID_BINDER_IPC=y`、`CONFIG_ANDROID_BINDERFS=y`、
  `CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"`（已写入 `phytium_defconfig` 与冻结配置，
  `binder` / `binderfs` 已编译进 `vmlinux`）。
- **7.3.10 API 适配**（示例）：`drm_atomic_commit`、`platform_device/pci_dev.remove` 返回 void、
  `timer_delete`/`container_of`、`spi_controller`/`spi_get_chipselect`/`spi_nor op_tmpl` 指针、
  `iio_device_claim_direct`、`min_queued_buffers`、`cpumap_print_list_to_buf`、
  `register_syscore`、`MAX_PAGE_ORDER`、`ida_alloc_max/ida_free`、`MODULE_IMPORT_NS("DMA_BUF")`、
  `kernel_ethtool_ts_info`、`dev_clear_dma_coherent`、`xdp_do_flush`、`dma_heap_ops.allocate` 的
  `u32/u64` 参数、`raise_irq` 的 `unsigned int type` + `PCI_IRQ_MSI`、`snd_soc_dapm_get_bias_level`、
  `SND_SOC_DAIFMT_CBP_CFP/CBC_CFC`、`snd_kcontrol_chip`、`pcim_iounmap_region` 等。
- **跳过项**：xhci Inspur 鼠标 quirk 已由 7.3.10 主线等价逻辑覆盖；NPEM、arch_topology、
  devfreq-governor.h、APEI task work 等 7.3.10 已存在，不重复移植。
- **MAINTAINERS** 已同步 v3.5 的新 binding / qspi-v2 条目。

## 08 —— warning fixes 详解

| Warning 类型 | 修法 |
|---|---|
| `-Wmissing-prototypes` | 仅本文件使用或仅通过函数指针引用的函数加 `static`；跨模块导出的 NAND 函数在 `phytium_nand.h` 补原型；DC/DP 补头文件 include 或前向声明 |
| `-Wunused-function` | 因关闭配置或仅保留调试入口而不再被调用的函数加 `__maybe_unused` |
| `-Wunused-but-set-variable` | 删除未使用变量（`status`、`hsub`、`phytium_crtc_state` 等） |
| `-Wempty-body` | 给 `phytium_npu_mm_mmu.c` 的空 `if` 体加 `{}` |

涉及 36 个文件：DRM（`phytium/` 与 `phytium_ftd330/`）、perf（ddr/msi/pcie/pcie_link）、
NPU（common/dev/mm_mmu/workqueue）、I2S / codec-v2、phytium-uart、usb_tcm、phytmac_main、
phytium-ps2、phytium_nand(.c/.h)、usb/phytium（dma/gadget/host）、usb/phytium_usb_v2/ring。

## 7.4 内核适配要点

- **Rust / Android Binder**：7.4 主线仅保留 Rust 版 Binder（`CONFIG_ANDROID_BINDER_IPC_RUST`，依赖 `MMU && NET && RUST`），
  binderfs 内置于 Rust 实现，无独立 `CONFIG_ANDROID_BINDERFS`。`config-7.4` 开启：
  `CONFIG_RUST=y`、`CONFIG_ANDROID_BINDER_IPC_RUST=y`、`CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"`。
- **v3.5 缺口回补**：`drivers/remoteproc/homo_remoteproc.c` + binding + Kconfig/Makefile（7.4 `platform_driver.remove`
  改为 `void` 原型），`sound/hda/core/stream.c` 在 `CONFIG_SND_HDA_PHYTIUM` 下对 WALLCLK 做 `/15`、`/25` 换算；
  7.3 系列同步由 `09-v3.5-gap-completion.patch` 回补。
- **macb（7.4 ctx/q 重构）**：按 7.4 的 `macb_context` + 每队列 `macb_txq/macb_rxq` 框架重移植飞腾
  PCSAUTONEG、2.5G/5G/10G HS-MAC、时钟选择、NCSI、TX/RX ring shuffle 与 DMA 低地址重试等钩子。
- **MMC**：`mmc_alloc_host()` 不再导出，飞腾 4 个 MMC host 驱动改用 `devm_mmc_alloc_host()` 并移除 `mmc_free_host()`。
- **DRM**：fbdev helper 头文件迁移到 `<drm/clients/drm_fbdev_helper.h>`（7.4 新签名 + `drm_client`/`.fbdev_probe`）；
  `drm_crtc_funcs`/`drm_plane_funcs` 的 `.reset` 改为 `.atomic_create_state` 返回全新 state，旧 state 由 core 调
  `atomic_destroy_state` 释放；`drm_atomic_helper_*_reset` 已移除。
- **HDA / remoteproc**：7.4 HDA 核心使用 `CONFIG_SND_HDA_PHYTIUM` WALLCLK 换算；homo 驱动 remove 返回 void。
- **配置**：`config-7.4` 在 7.4 上 `olddefconfig` 后保留 `CONFIG_ACPI_EC=y`、`CONFIG_MACB=y`、
  `CONFIG_SND_HDA_PHYTIUM=y`、`CONFIG_DRM_PHYTIUM=m`、`CONFIG_DRM_PHYTIUM_FTD330=m`、`CONFIG_PHYTIUM_NPU=m` 等。

## 验证结果（7.4）

| 维度 | 结果 |
|---|---|
| **补丁应用** | 干净 `linux-7.4` 树 `7.4/01`、`7.4/02` 均 `-F0` 应用成功，**0 reject / 0 fuzz**；`kernelrelease = 7.4.0-phytium` |
| **完整编译** | `make -j4` **EXIT=0，0 error / 0 warning / 0 modpost**；生成 `vmlinux`（37M）与 835 个 `.ko` |
| **Rust / Binder** | `CONFIG_RUST=y`、`CONFIG_ANDROID_BINDER_IPC_RUST=y`，Rust Binder 已链入 `vmlinux`；未使用系统 libclang-22，`LIBCLANG_PATH` 指向 `libclang-19` |
| **v3.5 缺口** | `homo_remoteproc`（built-in，`CPUHP_AP_HOMO_RPROC_STARTING`）与 `CONFIG_SND_HDA_PHYTIUM` WALLCLK 钩子均已编译进 `vmlinux` |
| **deb 打包** | `make LOCALVERSION= bindeb-pkg` **EXIT=0**：`linux-image-7.4.0-phytium`（25M，835 个 `.ko`，含 `phytium-dc-drm.ko`/`ftd330-drm-dc.ko`/`phytium_npu*.ko` 等）、`linux-headers-7.4.0-phytium`（9.1M）、`linux-libc-dev`（1.5M），版本 `7.4.0-gd1912825bdbf-3` |

> 打包环境提示：若容器禁止设置文件时间戳（`touch -d`/`utimensat` 返回 EPERM），Debian
> `install-extmod-build` 的 `tar -xf` 与 `dh_compress` 的 `gzip -9nf` 会报错退出。可在 `PATH` 前置
> 包装命令：`tar` 解包时追加 `--touch`、`gzip` 返回 2 但 `.gz` 已生成时返回 0（本次打包即用此方式）。

## 验证结果（7.3.10）

| 维度 | 结果 |
|---|---|
| **补丁应用** | 干净 7.3.10 树 `apply-all.sh`：01–08 全部 `-F0` 应用成功，**0 reject / 0 fuzz**，`kernelrelease = 7.3.10-phytium` |
| **逐字节复现** | 打补丁后的干净树与验证树（commit `de82f22da`）`git diff --quiet` → **完全一致**，无未跟踪文件，`.config` 一致 |
| **完整编译** | `make -j4 -k` **EXIT=0，0 error / 0 modpost / 0 undefined reference** |
| **Warning** | 强制重编全部补丁涉及 C 文件后 **0 warning**；最终增量全量构建 0 warning |
| **kernelrelease** | `7.3.10-phytium`（无 git 元数据的干净树） |
| **Deb 打包** | `make LOCALVERSION= bindeb-pkg` 成功生成 3 个包：`linux-image-7.3.10-phytium`、`linux-headers-7.3.10-phytium`、`linux-libc-dev`（arm64） |
| **kbuild lint** | `lint_kbuild.py`：无飞腾相关路径问题（88 条均为主线 Makefile 的既有假阳性） |
| **符号审计** | `audit_symbols.py`：port-added 122 个符号全部存在于 6.6，vendor-only 0，missing 0，leaked 0 |
| **覆盖率对比** | `compare_phytium.py --vendor gitee-6.6 --target verify-tree`：Kconfig 飞腾符号差 0、ACPI HID 差 0、compatible 差仅上游重构差异；详见交付日志 |

## 未启用的开关（源码已就绪，按需打开）

冻结 config 与官方 v3.5 `phytium_defconfig` 保持一致，以下保持关闭：

- `VNET_VENDOR_PHYTIUM`（随 v3.5 revert 禁用）
- `SPI_PHYTIUM_QSPI_V2`（源码已随 01/02 进入树，按需开启）
- `USB_CONFIGFS_USB_TCM` / `USB_F_USB_TCM`（gadget TCM）
- `PSWIOTLB`、`PHYTIUM_ERRATUM_FT3386` 等

```bash
scripts/config -e SPI_PHYTIUM_QSPI_V2
scripts/config -e USB_CONFIGFS_USB_TCM
make olddefconfig && make -j$(nproc)
```

## 已知限制

- 本机 FT-2000/4 无 HEST / SMMU 节点、独显是 amdgpu、ACPI 启动，RAS/CPER、SMMUv3、
  PCIe 热插拔、DTB 引导这些只有静态编译证据，实机验不到。
- `pci_epf_vnet.c` 因 v3.5 已 revert EPC vnet API 且 defconfig 禁用，不参与编译。
- patch 08 只解决 C 代码 warning；DTS 格式 warning 未处理。
- `config-7.3.3` 文件名为历史沿用，内容为 7.3.10 生成的配置；在 7.3.x 其他小版本上由
  `make olddefconfig` 自动适配。


## 目录总览

```
phytium-patches/
├── README.md
├── apply-all.sh                   ← 按 PATCHLEVEL 自动分流 7.3/7.4
├── build-kernel-deb.sh            ← 支持 7.3.x/7.4，自动探测 Rust 工具链
├── config-7.3.3
├── config-7.4
├── 01-ported-sources.patch
├── 02-kconfig-makefile-hunks.patch
├── 03-acpi-hotplug-cpu-fix.patch
├── 04-phytium-7.3.1.backport.patch
├── 05-7.4-adaptation-replay.patch
├── 06-upstream-hooks-completion.patch
├── 07-docs-configs-usb-tcm.patch
├── 08-warning-fixes.patch
├── 09-v3.5-gap-completion.patch
├── 7.4/
│   ├── 01-new-sources.patch
│   └── 02-existing-files-integration.patch
├── reference/                     ← 历史参考，不参与复现
└── tools/                         ← 复现/审计脚本
    ├── drop_dangling.py
    ├── audit_symbols.py
    ├── compare_phytium.py
    └── lint_kbuild.py
```

# phytium-patches —— 飞腾 7.3.x（7.3.10）补丁全集（SDK v3.5 基线）

生成日期：2026-12-20。把主线 `linux-7.3.10` 变成 `7.3.10-phytium` 所需的**全部**补丁集中在本目录，
按编号顺序应用即可逐字节复现。

本版以 gitee 官方 `phytium-linux-kernel/tree/linux-6.6` 最新快照（SDK v3.5，commit `c28f9dbd8`，6.6.133）
为 oracle，把 7.3.10 移植基线整体升级到 v3.5，并完成 7.3 API 适配、编译 warning 清零与端到端验证。

## 一键复现

```bash
tar -xf linux-7.3.10.tar.xz
bash phytium-patches/apply-all.sh linux-7.3.10

cd linux-7.3.10
make -j$(nproc)
```

`apply-all.sh` 要求目标树 `Makefile` 里 `VERSION = 7`、`PATCHLEVEL = 3`、`SUBLEVEL = <数字>`（支持 7.3.x）。
它以 `patch -p1 -f -F0` 依次应用 01–08，检查 `.rej`，然后复制 `config-7.3.3` 为 `.config` 并执行
`make olddefconfig`；不写 `/boot`、不打包、不重启。验证基线：`linux-7.3.10`，`kernelrelease = 7.3.10-phytium`。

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
| — | `config-7.3.3` | — | 9580 行 | 冻结配置（7.3.10 生成；文件名沿用历史命名，7.3.x 共用） |

**01–07 覆盖 568 个文件；08 再覆盖其中 36 个文件；合计 604 文件次（去重后 568 个文件），+169621 / −361 行。**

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
- 本目录不含内核源码、编译产物或 deb 包；交付产物位于
  `/home/yui/Documents/Trae-CN/temp_20261220_01`。

## 目录总览

```
phytium-patches/
├── README.md
├── apply-all.sh
├── build-kernel-deb.sh
├── config-7.3.3
├── 01-ported-sources.patch
├── 02-kconfig-makefile-hunks.patch
├── 03-acpi-hotplug-cpu-fix.patch
├── 04-phytium-7.3.1.backport.patch
├── 05-7.4-adaptation-replay.patch
├── 06-upstream-hooks-completion.patch
├── 07-docs-configs-usb-tcm.patch
├── 08-warning-fixes.patch
├── reference/                     ← 历史参考，不参与复现
└── tools/                         ← 复现/审计脚本
    ├── drop_dangling.py
    ├── audit_symbols.py
    ├── compare_phytium.py
    └── lint_kbuild.py
```

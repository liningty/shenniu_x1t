# shenniu_x1t

## 项目概述

本项目为神牛 X1T 系列引闪器增加 AD200 Pro II 的 `1/512` 无线功率设置，保留原有 `1/256` 档位。Python 构建脚本校验原厂 `.fri` 的 SHA-256，并按型号应用对应的 AVR 补丁。

手动闪光（`M`）下，尼康版在 `C.Fn-05` 选择 `Lo`。佳能、索尼版沿用原厂 `1/256` 选项来启用新档位。三版均可从整档 `1/256` 再降低一格到 `1/512`，引闪器显示 `Lo`。频闪（`Multi`）沿用原厂功率范围。

实测 X1T-N 的 USB DFU ID 为 `03eb:2fea`，对应 Atmel（现 Microchip）`ATxmega128B1` 主控，配有 128 KiB 程序 Flash 和 2 KiB EEPROM。 [Microchip 数据手册](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-8330-8-and-16-bit-AVR-Microcontroller-XMEGA-B-ATxmega64B1-ATxmega128B1_Datasheet.pdf)

## AD200 Pro II + R200 无线 TTL HSS 实验版

这是用于 **AD200 Pro II 灯体**的 V1.05 实验补丁。原厂固件在所分析的无线 TTL 路径中，会让 `R200/AD-S200` 灯头类型在收到 HSS 请求后执行一次普通闪光。补丁改动文件偏移 `0xDA78` 的一个字节，使这一分支进入原厂 HSS PWM 流程，继续使用该类型的原厂脉冲参数。两个子类型共用此分支。

实验固件 SHA-256 为 `3f0c5d4a25ae61d97cca008c15f5bf8581f4b7784dab8a700e6dbbec29d40b73`。 [GitHub 实验版及固件下载](https://github.com/liningty/shenniu_x1t/releases/tag/ad200proii-v1.05-ttl-hss-experimental)

构建需要 Python 3。脚本只接受与神牛原厂 V1.05 的 SHA-256 匹配的 `.bin`，输出路径须为新文件。 [神牛原厂 V1.05](https://godox.com/firmware-flash_3/)

```sh
python3 build_ad200proii_hss.py Godox_AD200ProII_V1.05/AD200ProII_V1.05.bin AD200ProII_V1.05_TTL_HSS_EXPERIMENTAL.bin
```

在已安装 Unicorn 2.1.4 的 Python 环境中，可以复现离线验证。

```sh
python3 tests/verify_ad200proii_hss.py Godox_AD200ProII_V1.05/AD200ProII_V1.05.bin AD200ProII_V1.05_TTL_HSS_EXPERIMENTAL.bin
```

112 组模拟覆盖两个无线接收入口、普通同步、HSS 请求和不同灯头。模拟记录了定时器写入。G3 实机刷写、出光均匀性及灯管和驱动电路的耐受性均待验证。神牛标注 R200 不支持 HSS，实验固件不应作为已验证的日常固件使用。 [R200 说明书](https://www.godox.com/static/upload/file/20230410/1681096036423293.pdf)

## 各版本适配与实机验证

| 型号 | 已比对的原厂固件 | 硬件平台与封装 | 原厂升级工具 | 改版状态 |
| --- | --- | --- | --- | --- |
| X1T-N（Nikon） | `X1T-N_V25.fri` | AVR · `.fri` | G1 | 实机确认刷写、读回和 AD200 Pro II 的 `1/512` 档位显示，光输出待测量。[下载尼康版](https://github.com/liningty/shenniu_x1t/releases/tag/x1t-n-v25-512) |
| X1T-C（Canon） | `X1T-C_V27.fri` | AVR · `.fri` | G1 | 实验版。离线验证通过，待实机验证。[下载佳能版](https://github.com/liningty/shenniu_x1t/releases/download/x1t-c-s-512-experimental/X1T-C_V27_512.fri) |
| X1T-S（Sony） | `X1T-S_V19.fri` | AVR · `.fri` | G1 | 实验版。离线验证通过，待实机验证。[下载索尼版](https://github.com/liningty/shenniu_x1t/releases/download/x1t-c-s-512-experimental/X1T-S_V19_512.fri) |
| X1T-F（Fujifilm） | `X1T-F_V07.dfu` | ARM Thumb · DfuSe | G2 | 暂不支持 |
| X1T-O（Olympus / Panasonic） | `X1T-O_V06.dfu` | ARM Thumb · DfuSe | G2 | 暂不支持 |

佳能和索尼各自定位了拨轮、LCD、EEPROM 和 RF 功率编码入口。离线模拟覆盖单组和多组调节、`1/256` 与 `Lo` 的功率命令、屏显和设置读写。富士和奥林巴斯版使用 ARM Thumb 指令和 DfuSe 封装，现有 AVR 补丁和 `.fri` 构建器无法直接用于这两个型号，需要独立移植和验证。 [神牛 X1 系列固件](https://www.godox.com/product-d/X1C.html) · [神牛原厂升级工具](https://godox.com/firmware-launcher-installers/)

### 刷写风险

这是第三方固件。佳能和索尼的刷写、相机热靴通信、TTL、HSS 和实际闪光输出都需要在对应实机上验证。选错型号或刷写中途断开 USB 可能导致设置丢失、引闪异常或设备无法启动。刷前记录当前设置并保留对应型号的原厂固件。如果设备还能进入 USB 升级模式，可尝试用 Godox G1 刷回原厂版本。

## 1. 运行程序并生成固件

构建脚本需要 Python 3 和 AVR GNU Binutils（`avr-as`、`avr-ld`、`avr-objcopy`、`avr-nm`）。在 macOS 上可用 Homebrew 安装工具，`dfu-programmer` 用于下一节的 USB 刷写。 [Homebrew AVR 工具链](https://github.com/osx-cross/homebrew-avr) · [dfu-programmer](https://formulae.brew.sh/formula/dfu-programmer)

```sh
brew tap osx-cross/avr
brew install avr-binutils dfu-programmer
```

下载并解压对应型号的原厂固件，将 `.fri` 放在仓库根目录。脚本按原厂文件的 SHA-256 自动选择补丁。 [神牛固件下载](https://www.godox.com/product-d/X1C.html)

```sh
python3 build_x1tn_512.py --help
python3 build_x1tn_512.py X1T-N_V25.fri X1T-N_V25_512.fri
python3 build_x1tn_512.py X1T-C_V27.fri X1T-C_V27_512.fri
python3 build_x1tn_512.py X1T-S_V19.fri X1T-S_V19_512.fri
```

如果 AVR 工具目录不在 `PATH` 中，可以先把该目录加入 `PATH`，或在构建命令末尾加上 `--toolchain-bin /你的工具链路径/bin`。下方刷写命令也需要从 `PATH` 找到 `avr-objcopy`。脚本会输出改版文件的 SHA-256，并要求使用一个尚未存在的输出文件路径。

## 2. 在 macOS 上刷写 X1T-N

### 准备文件和设备

把生成或下载的 `X1T-N_V25_512.fri` 放在仓库根目录，并在该目录执行后续命令。USB DFU 使用 Intel HEX，刷写命令会从 `.fri` 中提取所需文件。

核对机身型号为 `X1T-N`。关机取出电池，用支持数据传输的 Micro-USB 线连接电脑。实测设备在 USB 中显示为 `DUF GODOX`，厂商和产品 ID 为 `03eb:2fea`。确认电脑只连接这一台待刷设备，并用下面的命令检查 DFU 是否可访问。若报 `no device present`，先检查数据线、USB 接口和连接状态。

```sh
dfu-programmer atxmega128b1 get bootloader-version
```

### 备份、刷写和读回

实测整片擦除会清空保存设置的 EEPROM。以下命令先备份 Flash 和 EEPROM，再写入固件、恢复设置并读回校验。保留终端打印的备份目录，刷写和校验期间保持 USB 连接。

```sh
(
  set -eu
  backup=$(mktemp -d ./x1t-n-backup.XXXXXX)
  printf '备份目录 %s\n' "$backup"

  python3 - "$backup/X1T-N_V25_512.hex" <<'PY'
import sys
from pathlib import Path
from build_x1tn_512 import read_firmware, rotate

package = Path("X1T-N_V25_512.fri").read_bytes()
header, _, _ = read_firmware(package)
if not header.startswith(b"X1T-N\0"):
    sys.exit("此 DFU 流程适用于尼康版 X1T-N")
Path(sys.argv[1]).write_bytes(rotate(package, decode=True)[32:])
PY

  dfu-programmer atxmega128b1 read --bin > "$backup/application.bin"
  dfu-programmer atxmega128b1 read --eeprom --bin > "$backup/eeprom.bin"
  test "$(wc -c < "$backup/application.bin" | tr -d '[:space:]')" -eq 131072
  test "$(wc -c < "$backup/eeprom.bin" | tr -d '[:space:]')" -eq 2048
  avr-objcopy -I binary -O ihex "$backup/application.bin" "$backup/application.hex"
  avr-objcopy -I binary -O ihex "$backup/eeprom.bin" "$backup/eeprom.hex"

  dfu-programmer atxmega128b1 flash --erase-first "$backup/X1T-N_V25_512.hex"
  dfu-programmer atxmega128b1 read --eeprom --bin > "$backup/eeprom-erased.bin"
  python3 - "$backup/eeprom-erased.bin" <<'PY'
import sys
from pathlib import Path

if Path(sys.argv[1]).read_bytes() != b"\xff" * 2048:
    sys.exit("EEPROM 擦除校验失败")
PY
  dfu-programmer atxmega128b1 flash --eeprom --force "$backup/eeprom.hex"

  dfu-programmer atxmega128b1 read --bin > "$backup/application-after.bin"
  dfu-programmer atxmega128b1 read --eeprom --bin > "$backup/eeprom-after.bin"
  cmp "$backup/eeprom.bin" "$backup/eeprom-after.bin"

  python3 - "$backup/application-after.bin" <<'PY'
import sys
from pathlib import Path
from build_x1tn_512 import read_firmware

_, image, _ = read_firmware(Path("X1T-N_V25_512.fri").read_bytes())
expected = bytes(image).ljust(131072, b"\xff")
if Path(sys.argv[1]).read_bytes() != expected:
    sys.exit("Flash 读回内容与改版固件不一致")
print("Flash 和 EEPROM 均通过逐字节校验。")
PY

  dfu-programmer atxmega128b1 launch
)
```

校验通过后拔掉 USB，装回电池并开机。如果刷写中途出错，保留第一次备份，回滚时使用这份备份。如需退回同一台设备刷写前的状态，使用其备份目录下的 `application.hex` 执行 `flash --erase-first`，确认 EEPROM 已擦空后，用同一目录的 `eeprom.hex` 执行 `flash --eeprom --force`。读回后分别与备份的 `application.bin` 和 `eeprom.bin` 比对，再执行 `launch`。

## 3. 在 Windows 上用 Godox G1 刷写

以下是神牛为 X1T-N、X1T-C 和 X1T-S 提供的 G1 流程。改版 `.fri` 保留了对应型号的头部和校验格式，经 G1 刷写仍待实机验证。 [Godox G1 V0.4 下载](https://www.godox.com/firmware-launcher-installers/) · [神牛升级步骤](https://cn.godox.com/FAQ-others/)

1. 下载并解压 **Godox G1 Launcher V0.4**，运行安装程序，完成附带的 USB 驱动安装。
2. 核对引闪器机身标识并下载该型号的 `_512.fri`。用 PowerShell 运行 `Get-FileHash .\X1T-C_V27_512.fri -Algorithm SHA256`，将文件名换成实际下载的文件，与 Release 页面上的 SHA-256 核对。
3. 在 G1 点击 **Select File**（选择文件），打开对应的 `.fri`。关闭引闪器、取出电池，用支持数据传输的 Micro-USB 线连接电脑。
4. 点击 **Connect**（连接设备），看到 `Connect completed.` 后点 **Upgrade**（升级）。如果连接失败，检查驱动、USB 数据线和接口。刷写期间保持 USB 连接，等待 `Upgrade completed.`。
5. 拔掉 USB，装回电池开机，按下一节检查档位。如果引闪器启动异常且 G1 仍能连接，选择该型号的原厂 `.fri`，按相同步骤回退。

## 4. 验证固件和新档位

改版保留了原厂版本显示（尼康 `U-25`、佳能 `U-27`、索尼 `U-19`）。尼康版可重新连接 USB DFU，单独读回 Flash 检查。

```sh
dfu-programmer atxmega128b1 read --bin > X1T-N_readback.bin &&
  shasum -a 256 X1T-N_readback.bin
```

尼康改版的 128 KiB Flash 读回镜像 SHA-256 为 `780693db586c6c407d17390897f6196cfe58382978ea7dccb95501286895002a`。读回完成后可运行 `dfu-programmer atxmega128b1 launch` 退出 DFU，再拔掉 USB、装电池开机。

1. 长按 `CH/OK` 约 2 秒进入 `Fn`。转动拨轮选中 `05`，按 `GR` 进入编辑。尼康选 `Lo`，佳能和索尼选 `1/256`（佳能部分界面显示 `on`）。按 `GR` 确认，按 `MODE` 退出。 [神牛 X1 系列说明书](https://www.godox.com/product-d/X1C.html)
2. 将 AD200 Pro II 设为无线接收，频道、组别和无线 ID 与引闪器匹配。在引闪器上将对应组设为 `M`，先调到整档 `1/256`，再向低功率调一格。引闪器应显示 `Lo`，灯端应显示 `1/512`。向高功率调一格应回到 `1/256`。
3. 分别在 `1/256` 和 `Lo` 按 `TEST` 试闪，记录灯端显示的功率和是否正常出光。若要比较实际输出，固定相机曝光、灯距和环境光，分别拍摄相同目标，或用闪光测光表对比。
4. 确认设置后等几秒再关机，开机后检查 `C.Fn-05` 和组功率是否保存。尼康版可将 `C.Fn-05` 切回 `1/256`。佳能和索尼可将它切回 `1/128`，关闭扩展档位。

### 实机照片

两张照片均使用频道 21、A 组、`M` 模式。左图记录 `1/256 +0.3`，右图记录 X1T-N 显示 `1/Lo` 时，AD200 Pro II 显示 `1/512`。

| `1/256 +0.3` | 引闪器 `1/Lo` · 灯端 `1/512` |
| --- | --- |
| ![X1T-N 与 AD200 Pro II 的 A 组显示 1/256 加 0.3 档](docs/images/x1tn-ad200-pro-ii-256-plus-03.jpg) | ![X1T-N 的 A 组显示 1/Lo，AD200 Pro II 显示 1/512](docs/images/x1tn-ad200-pro-ii-512.jpg) |

已在一台 X1T-N 上写入并逐字节读回确认。离线验证覆盖两种 LCD 布局、档位调整、无线发包和设置保存。实机照片确认了灯端功率显示，实际光输出仍待测量。

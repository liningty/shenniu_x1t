# shenniu_x1t

## 项目概述

本项目研究为神牛 X1T 系列引闪器增加 AD200 Pro II 的 `1/512` 无线功率设置。已发布的改版基于尼康版 X1T-N V25。Python 构建脚本以原厂 `.fri` 为输入，校验文件后应用 AVR 补丁并生成可刷写的固件包。

手动闪光（`M`）的 `C.Fn-05` 提供 `1/128`、`1/256` 和 `Lo` 三种功率下限。选择 `Lo` 后，从整档 `1/256` 再降低一格即可到 `1/512`。频闪（`Multi`）在此设置下的功率下限为 `1/256`。

实测 X1T-N 的 USB DFU ID 为 `03eb:2fea`，对应 Atmel（现 Microchip）`ATxmega128B1` 主控，配有 128 KiB 程序 Flash 和 2 KiB EEPROM。 [Microchip 数据手册](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-8330-8-and-16-bit-AVR-Microcontroller-XMEGA-B-ATxmega64B1-ATxmega128B1_Datasheet.pdf)

## 各版本适配与实机验证

| 型号 | 已比对的原厂固件 | 硬件平台与封装 | 原厂升级工具 | 改版状态 |
| --- | --- | --- | --- | --- |
| X1T-N（Nikon） | `X1T-N_V25.fri` | AVR · `.fri` | G1 | 已发布。实机确认刷写、读回和 AD200 Pro II 的 `1/512` 档位显示，光输出待测量 |
| X1T-C（Canon） | `X1T-C_V27.fri` | AVR · `.fri` | G1 | 已比对原厂固件，待移植和实机验证 |
| X1T-S（Sony） | `X1T-S_V19.fri` | AVR · `.fri` | G1 | 已比对原厂固件，待移植和实机验证 |
| X1T-F（Fujifilm） | `X1T-F_V07.dfu` | ARM Thumb · DfuSe | G2 | 已比对原厂固件，待移植和实机验证 |
| X1T-O（Olympus / Panasonic） | `X1T-O_V06.dfu` | ARM Thumb · DfuSe | G2 | 已比对原厂固件，待移植和实机验证 |

Canon 和 Sony 的固件封装与尼康版同属 `.fri`。逐一比对尼康 V25 的 23 处补丁入口，同地址的原始字节均不一致。Fujifilm 和 Olympus 的 `.dfu` 使用 ARM 指令和 DfuSe 封装，需要按各自固件移植。 [神牛 X1 系列固件](https://www.godox.com/product-d/X1C.html) · [神牛原厂升级工具](https://godox.com/firmware-launcher-installers/)

移植后，每个型号都要用对应实机验证刷写与启动、`1/256` 和 `1/512` 档位、AD200 Pro II 的功率同步与试闪，以及关机后设置保存。当前发布的 `X1T-N_V25_512.fri` 用于尼康版 X1T-N，刷写按第 2 节操作。 [GitHub Release](https://github.com/liningty/shenniu_x1t/releases/tag/x1t-n-v25-512)

## 1. 运行程序并生成固件

构建脚本需要 Python 3 和 AVR GNU Binutils（`avr-as`、`avr-ld`、`avr-objcopy`、`avr-nm`）。在 macOS 上可用 Homebrew 安装工具，`dfu-programmer` 用于下一节的 USB 刷写。 [Homebrew AVR 工具链](https://github.com/osx-cross/homebrew-avr) · [dfu-programmer](https://formulae.brew.sh/formula/dfu-programmer)

```sh
brew tap osx-cross/avr
brew install avr-binutils dfu-programmer
```

从神牛下载 `X1T-N_V25`，解压后将 `X1T-N_V25.fri` 放在仓库根目录。脚本只接受这个原厂文件，并会校验其 SHA-256。 [神牛固件下载](https://www.godox.com/product-d/X1C.html)

```sh
python3 build_x1tn_512.py --help
python3 build_x1tn_512.py X1T-N_V25.fri X1T-N_V25_512.fri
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
read_firmware(package)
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

原厂 `X1T-N_V25.fri` 可在 Windows 上通过 Godox G1 刷写。改版固件的写入和读回使用的是上述 macOS DFU 流程，G1 写入改版 `.fri` 的方式尚未实测。 [神牛升级工具下载](https://godox.com/firmware-launcher-installers/)

## 3. 验证固件和新档位

改版保留了原厂版本显示 `U-25`。已刷写的设备可以重新连接 USB DFU，单独读回 Flash 检查。

```sh
dfu-programmer atxmega128b1 read --bin > X1T-N_readback.bin &&
  shasum -a 256 X1T-N_readback.bin
```

当前改版的 128 KiB Flash 读回镜像 SHA-256 为 `780693db586c6c407d17390897f6196cfe58382978ea7dccb95501286895002a`。读回完成后可运行 `dfu-programmer atxmega128b1 launch` 退出 DFU，再拔掉 USB、装电池开机。

1. 长按 `CH/OK` 约 2 秒进入 `Fn`。转动拨轮选中 `05`，按 `GR` 进入编辑，选中 `Lo`，再按 `GR` 确认、按 `MODE` 退出。 [神牛 X1N 说明书](https://godox.com/static/upload/file/20230226/1677396354118826.pdf)
2. 将 AD200 Pro II 设为无线接收，频道、组别和无线 ID 与引闪器匹配。在 X1T-N 上将对应组设为 `M`，先调到整档 `1/256`，再向低功率调一格。引闪器 LCD 显示 `1/Lo`，灯端显示 `1/512`。向高功率调一格应回到 `1/256`。
3. 分别在 `1/256` 和 `Lo` 按 `TEST` 试闪，记录灯端显示的功率和是否正常出光。若要比较实际输出，固定相机曝光、灯距和环境光，分别拍摄相同目标，或用闪光测光表对比。
4. 确认设置后等几秒再关机，开机后检查 `C.Fn-05` 和组功率是否保存。想恢复原有的 `1/256` 下限，可将 `C.Fn-05` 切回 `1/256`。

### 实机照片

两张照片均使用频道 21、A 组、`M` 模式。左图记录 `1/256 +0.3`，右图记录 X1T-N 显示 `1/Lo` 时，AD200 Pro II 显示 `1/512`。

| `1/256 +0.3` | 引闪器 `1/Lo` · 灯端 `1/512` |
| --- | --- |
| ![X1T-N 与 AD200 Pro II 的 A 组显示 1/256 加 0.3 档](docs/images/x1tn-ad200-pro-ii-256-plus-03.jpg) | ![X1T-N 的 A 组显示 1/Lo，AD200 Pro II 显示 1/512](docs/images/x1tn-ad200-pro-ii-512.jpg) |

已在一台 X1T-N 上写入并逐字节读回确认。离线验证覆盖两种 LCD 布局、档位调整、无线发包和设置保存。实机照片确认了灯端功率显示，实际光输出仍待测量。

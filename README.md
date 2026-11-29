# shenniu_x1t

为神牛尼康版 X1T-N V25 增加 M 档 `1/512` 整档，适用于支持该功率的闪光灯，例如 AD200 Pro II。

- `C.Fn-05` 保留 `1/128` 和 `1/256` 两个下限，并增加 `Lo`。
- 选择 `Lo` 后，在 M 档从 `1/256` 再降低一格即可切换到 `1/512`。LCD 用 `Lo` 标记该档位。
- 频闪模式在 `Lo` 设置下仍使用 `1/256` 下限。

## 构建

准备 Python 3 和 AVR GNU Binutils（`avr-as`、`avr-ld`、`avr-objcopy`、`avr-nm`），并从神牛官网下载和解压尼康版 [X1T-N V25 固件](https://www.godox.com/product-d/X1C.html)。

```sh
python3 build_x1tn_512.py X1T-N_V25.fri X1T-N_V25_512.fri
```

如果工具不在 `PATH` 上，可以在命令末尾加上 `--toolchain-bin /path/to/avr/bin`。脚本会校验原厂文件的 SHA-256，并为修改后的 Intel HEX 数据重新计算记录校验和与包头摘要。

## 验证状态

离线验证覆盖了档位调整、普通引闪和 TEST 发包、设置保存和重载，以及两种 LCD 绘制路径。改版程序已通过 USB DFU 写入一台 X1T-N，并逐字节读回校验。实机屏显和 AD200 Pro II 的闪光输出仍待验证。

#!/usr/bin/env python3
"""Build 1/512 firmware for X1T-N V25, X1T-C V27, or X1T-S V19."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile

from x1t_avr_ports import PORTS


FACTORY_SHA256 = "e158589b9d21e832ba90ee9a6f83bcd17b5a8558f5cc04181295da9d4636aba8"
TABLE_START = 0x08CE
TABLE_END = 0x0ACE
DIGITS_START = 0xB2B8
DIGITS_END = 0xB32C

# X1T-N uses byte addresses in Intel HEX, but word addresses in jump tables.
# The new routines occupy the former duplicate 256-entry RF lookup table
# and the return blocks that used to serve that table.
# The 49-entry converter at 0xAC9C has the same stock output for all 256
# input bytes, including the 0xFF off sentinel and the out-of-range fallback.
PATCH_ASM = r"""
.equ OPTION, 0x269f
.equ MULTI, 0x269e
.equ LOW, 0x36
.equ STOCK_256, 0x30
.equ STOCK_128, 0x2a
.equ POWER, 0x26b9
.equ POWER_WHOLE, 0x26e3
.equ GLYPH_L, 0x40
.equ GLYPH_O, 0x13

.text
wire_power:
    cpi r24, LOW
    breq wire_low
    cpi r24, 0xff
    brne wire_stock
    jmp 0xad16
wire_stock:
    jmp 0xaca0
wire_low:
    lds r30, OPTION
    cpi r30, 2
    brne wire_legacy
    lds r30, MULTI
    tst r30
    brne wire_256
    ldi r24, 0x5a
    ret
wire_legacy:
    tst r30
    brne wire_256
    ldi r24, 0x46
    ret
wire_256:
    ldi r24, 0x50
    ret

; Only the new lowest-power option in M mode admits the extra whole stop.
can_dim_to_low:
    cpi r30, STOCK_256
    breq check_option
    cpi r30, LOW
    brne dim_unavailable
check_option:
    push r18
    lds r18, OPTION
    cpi r18, 2
    brne checked_option
    lds r18, MULTI
    tst r18
checked_option:
    pop r18
dim_unavailable:
    ret

save_rotary_power:
    sts POWER, r24
    sts POWER_WHOLE, r24
    ret

.macro single_adjust name, test, value, resume, commit
\name:
    \test
    brne 1f
    ldi r24, \value
    rcall save_rotary_power
    jmp \commit
1:
    cpi r30, 0x31
    cpc r31, r1
    jmp \resume
.endm

single_adjust single_brighter_a, "cpi r30, LOW", STOCK_256, 0x84f2, 0x8680
single_adjust single_brighter_b, "cpi r30, LOW", STOCK_256, 0x8702, 0x8890
single_adjust single_dimmer_a, "rcall can_dim_to_low", LOW, 0x915c, 0x9330
single_adjust single_dimmer_b, "rcall can_dim_to_low", LOW, 0x93b2, 0x9586

group_brighter:
    ld r16, X
    ldi r17, 0
    cpi r16, LOW
    brne group_brighter_stock
    ldi r18, STOCK_256
    rcall save_group_power
    jmp 0x7c86
group_brighter_stock:
    jmp 0x7b82

group_dimmer:
    rcall can_dim_to_low
    brne group_dimmer_stock
    ldi r18, LOW
    rjmp save_group_power
group_dimmer_stock:
    cpi r30, 0x31
    cpc r31, r1
    jmp 0x7c9c

save_group_power:
    st X, r18
    movw r30, r20
    add r30, r24
    adc r31, r25
    st Z, r18
    ret

; The original unified group adjustment stops as soon as any M group
; is at the configured limit.
group_dimmer_limit_a:
    ld r24, X
    cpi r25, 2
    breq group_limit_low_a
    cpi r24, STOCK_256
    jmp 0x960e
group_limit_low_a:
    cpi r24, LOW
    jmp 0x960e

group_dimmer_limit_b:
    ldi r26, STOCK_128
    tst r24
    breq group_limit_ready_b
    ldi r26, STOCK_256
    cpi r24, 2
    brne group_limit_ready_b
    ldi r26, LOW
group_limit_ready_b:
    jmp 0x9844

; Accept the new value in the two stored group-power arrays. Once the
; C.Fn settings have been read, clamp a stale Lo to the selected limit.
read_group_power:
    cpi r24, LOW
    brne read_group_stock
    jmp 0x6650
read_group_stock:
    cpi r30, 0x31
    cpc r31, r1
    jmp 0x6646

read_group_whole:
    cpi r24, LOW
    breq read_whole_valid
    cpi r24, STOCK_256
    breq read_whole_valid
    jmp 0x66c6
read_whole_valid:
    jmp 0x66cc

boot_limit:
    lds r24, OPTION
    rcall clamp_stale_low
    jmp 0x68a0

lower_menu_limit:
    rcall clamp_stale_low
    tst r24
    brne menu_limit_done
    jmp 0x8d20
menu_limit_done:
    jmp 0x996a

clamp_stale_low:
    cpi r24, 2
    breq clamp_done
    ldi r18, STOCK_128
    tst r24
    breq clamp_groups
    ldi r18, STOCK_256
clamp_groups:
    ldi r26, 0x14
    ldi r27, 0x27
    ldi r30, 0xef
    ldi r31, 0x25
    ldi r20, 6
clamp_one_group:
    ld r19, X
    cpi r19, LOW
    brne check_whole
    st X, r18
    st Z, r18
check_whole:
    ld r19, Z
    cpi r19, LOW
    brne next_group
    st Z, r18
next_group:
    adiw r26, 1
    adiw r30, 1
    dec r20
    brne clamp_one_group
clamp_done:
    ret

; Existing full digits can draw L and o. The reduced hundreds glyph
; is bypassed so no unsupported segment combination is needed.
menu_display:
    cpi r24, 2
    breq menu_show_low
    cpi r24, 1
    breq menu_show_256
    jmp 0x527e
menu_show_256:
    jmp 0x525c
menu_show_low:
    ldi r24, GLYPH_L
    ldi r22, 8
    call 0x1c7e
    ldi r24, GLYPH_O
    ldi r22, 10
    call 0x1c7e
    jmp 0x5424

display_legacy_a:
    cpi r17, LOW
    breq render_low_a
    cpi r29, STOCK_128
    breq legacy_stock_a
    jmp 0x424e
legacy_stock_a:
    jmp 0x424c
display_power_a:
    cpi r30, LOW
    brne display_stock_a
render_low_a:
    ldi r24, GLYPH_L
    ldi r22, GLYPH_O
    clr r16
    jmp 0x43cc
display_stock_a:
    cpi r30, 0x31
    cpc r31, r1
    jmp 0x42c2

display_legacy_b:
    cpi r29, LOW
    breq render_low_b
    cpi r28, STOCK_128
    breq legacy_stock_b
    jmp 0x44ac
legacy_stock_b:
    jmp 0x44aa
display_power_b:
    cpi r30, LOW
    brne display_stock_b
render_low_b:
    ldi r31, GLYPH_L
    mov r14, r31
    ldi r16, GLYPH_O
    mov r15, r1
    jmp 0x4724
display_stock_b:
    cpi r30, 0x31
    cpc r31, r1
    jmp 0x4522

.section .digits,"ax",@progbits
menu_legacy:
    cpi r24, 2
    breq menu_legacy_low
    tst r24
    brne menu_legacy_nonzero
    jmp 0x518e
menu_legacy_nonzero:
    jmp 0x5190
menu_legacy_low:
    ldi r28, GLYPH_L
    ldi r29, GLYPH_O
    jmp 0x523a

digit_legacy:
    cpi r24, GLYPH_L
    brne digit_legacy_stock
    ldi r28, 0xa1
    jmp 0x1b54
digit_legacy_stock:
    subi r30, 0xa4
    sbci r31, 0xdf
    jmp 0x1b52

digit_left:
    push r28
    push r29
    cpi r24, GLYPH_L
    brne digit_left_stock
    ldi r28, 0xa1
    jmp 0x1bb4
digit_left_stock:
    jmp 0x1ba8

digit_group:
    push r28
    push r29
    mov r29, r22
    cpi r24, GLYPH_L
    brne digit_group_stock
    ldi r28, 0xa1
    jmp 0x1c90
digit_group_stock:
    jmp 0x1c84
"""

HOOKS = {
    0x1B4E: "digit_legacy",
    0x1BA4: "digit_left",
    0x1C7E: "digit_group",
    0x4248: "display_legacy_a",
    0x42BE: "display_power_a",
    0x44A6: "display_legacy_b",
    0x451E: "display_power_b",
    0x518A: "menu_legacy",
    0x5258: "menu_display",
    0x6642: "read_group_power",
    0x66C2: "read_group_whole",
    0x689C: "boot_limit",
    0x7B7E: "group_brighter",
    0x7C98: "group_dimmer",
    0x84EE: "single_brighter_a",
    0x86FE: "single_brighter_b",
    0x8D1C: "lower_menu_limit",
    0x9158: "single_dimmer_a",
    0x93AE: "single_dimmer_b",
    0x960A: "group_dimmer_limit_a",
    0x983A: "group_dimmer_limit_b",
    0xAC9C: "wire_power",
    0xB2B4: 0xAC9C,
}

# Cf.05 = 2 keeps the old 1/256 behavior in the Multi adjustment branches.
REPLACEMENTS = {
    0x7CDC: ("213041f4", "222341f0"),
    0x9196: ("813079f4", "882379f0"),
    0x93EC: ("813079f4", "882379f0"),
    0xE425: ("01", "02"),  # C.Fn-05 limit for EEPROM loading.
    0xE47F: ("01", "02"),  # C.Fn-05 limit for rotary adjustment.
}


def rotate(data, decode):
    result = bytearray()
    for offset, value in enumerate(data):
        shift = 2 + offset % 4
        if not decode:
            shift = 8 - shift
        result.append(((value << shift) | (value >> (8 - shift))) & 0xFF)
    return bytes(result)


def read_firmware(package):
    decoded = rotate(package, decode=True)
    header, text = decoded[:32], decoded[32:]
    if header[:6] not in (b"X1T-N\0", b"X1T-C\0", b"X1T-S\0"):
        raise ValueError("Invalid X1T-N, X1T-C, or X1T-S firmware header")
    if header[16:] != hashlib.md5(text).digest():
        raise ValueError("Invalid Intel HEX digest")
    lines = text.split(b"\r\n")
    if lines[-2:] != [b":00000001FF", b""]:
        raise ValueError("Invalid Intel HEX end of file")

    image = bytearray()
    lengths = []
    for line in lines[:-2]:
        fields = bytes.fromhex(line[1:].decode("ascii"))
        count, address, kind = struct.unpack(">BHB", fields[:4])
        if (
            not line.startswith(b":")
            or sum(fields) % 256
            or kind != 0
            or address != len(image)
            or count != len(fields) - 5
        ):
            raise ValueError(f"Invalid Intel HEX data record at {address:#06x}")
        image.extend(fields[4:-1])
        lengths.append(count)
    return header[:16], image, lengths


def write_firmware(header, image, lengths):
    lines = []
    address = 0
    for count in lengths:
        fields = struct.pack(">BHB", count, address, 0) + image[address : address + count]
        fields += bytes([-sum(fields) % 256])
        lines.append(b":" + fields.hex().upper().encode("ascii") + b"\r\n")
        address += count
    text = b"".join(lines) + b":00000001FF\r\n"
    return rotate(header + hashlib.md5(text).digest() + text, decode=False)


def assemble(toolchain_dir, assembly=PATCH_ASM, text_start=TABLE_START, digits_start=DIGITS_START):
    def run(name, *args):
        binary = toolchain_dir / name if toolchain_dir else name
        return subprocess.check_output([binary, *args], text=True)

    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "patch.s"
        obj = source.with_suffix(".o")
        elf = source.with_suffix(".elf")
        code = source.with_suffix(".bin")
        digits = source.with_suffix(".digits")
        layout = source.with_suffix(".ld")
        source.write_text(assembly, encoding="ascii")
        digits_layout = (
            f"    .digits {digits_start:#x} : {{ *(.digits) }}\n"
            if digits_start is not None
            else ""
        )
        layout.write_text(
            "SECTIONS {\n"
            f"    .text {text_start:#x} : {{ *(.text) }}\n"
            f"{digits_layout}"
            "}\n",
            encoding="ascii",
        )
        run("avr-as", "-mmcu=atxmega128a4u", "-o", obj, source)
        run("avr-ld", "-m", "avrxmega7", "-T", layout, obj, "-o", elf)
        run("avr-objcopy", "-O", "binary", "--only-section=.text", elf, code)
        if digits_start is not None:
            run("avr-objcopy", "-O", "binary", "--only-section=.digits", elf, digits)
        symbols = {}
        for line in run("avr-nm", "-P", elf).splitlines():
            columns = line.split()
            if len(columns) >= 3 and columns[1] in ("T", "t"):
                symbols[columns[0]] = int(columns[2], 16)
        digit_code = digits.read_bytes() if digits_start is not None else b""
        return code.read_bytes(), digit_code, symbols


def avr_jump(address):
    if address % 2 or not 0 <= address <= 0x1FFFE:
        raise ValueError(f"Unsupported AVR jump target {address:#x}")
    return struct.pack("<HH", 0x940C, address // 2)


def stock_rf_value(image, index):
    address = 2 * struct.unpack_from("<H", image, TABLE_START + 2 * index)[0]
    word, ret = struct.unpack_from("<HH", image, address)
    assert word & 0xF0F0 == 0xE080 and ret == 0x9508
    return (word >> 4 & 0xF0) | (word & 0x0F)


def build(package, toolchain_dir):
    digest = hashlib.sha256(package).hexdigest()
    port = PORTS.get(digest)
    if digest != FACTORY_SHA256 and port is None:
        raise ValueError("Expected the exact factory X1T-N V25, X1T-C V27, or X1T-S V19 .fri")
    header, image, lengths = read_firmware(package)
    if write_firmware(header, image, lengths) != package:
        raise ValueError("Factory package did not round-trip")
    if port is not None:
        if not header.startswith(port.header):
            raise ValueError("Factory digest and model header disagree")
        apply_port(image, lengths, port, toolchain_dir)
    else:
        apply_nikon_patch(image, toolchain_dir)

    result = write_firmware(header, image, lengths)
    checked_header, checked_image, checked_lengths = read_firmware(result)
    if (checked_header, checked_image, checked_lengths) != (header, image, lengths):
        raise ValueError("Patched package failed round-trip validation")
    return result


def apply_port(image, lengths, port, toolchain_dir):
    # Keep the original code, lookup tables and startup data at their existing
    # addresses. The approved HEX file uses 16-bit byte addresses.
    start = len(image)
    code, _, symbols = assemble(toolchain_dir, port.assembly, start, None)
    if start % 2 or not code or len(code) % 2 or start + len(code) > 0x10000:
        raise ValueError("Port code does not fit the AVR application image")
    for address, label in port.hooks.items():
        target = symbols[label]
        if not 0 <= address <= start - 4 or not start <= target < start + len(code):
            raise ValueError(f"Port hook outside its expected range at {address:#06x}")
        image[address : address + 4] = avr_jump(target)
    image.extend(code)
    # Continue the vendor's 16-byte record layout through the appended code.
    last_record = start - lengths.pop()
    lengths.extend(min(16, len(image) - address) for address in range(last_record, len(image), 16))


def apply_nikon_patch(image, toolchain_dir):
    expected_rf = {
        step * 2: (step * 10 + 1) // 3 for step in range(25)
    }
    expected_rf[255] = 255
    for index in range(256):
        if stock_rf_value(image, index) != expected_rf.get(index, 70):
            raise ValueError(f"Unexpected duplicate RF lookup at index {index}")

    code, digits, symbols = assemble(toolchain_dir)
    for start, end, block in (
        (TABLE_START, TABLE_END, code),
        (DIGITS_START, DIGITS_END, digits),
    ):
        if len(block) > end - start or len(block) % 2:
            raise ValueError(f"Assembly exceeds the reserved range at {start:#06x}")
        image[start : start + len(block)] = block
    for address, label in HOOKS.items():
        target = symbols[label] if isinstance(label, str) else label
        image[address : address + 4] = avr_jump(target)
    for address, (old, new) in REPLACEMENTS.items():
        expected, replacement = bytes.fromhex(old), bytes.fromhex(new)
        if image[address : address + len(expected)] != expected:
            raise ValueError(f"Unexpected bytes at {address:#06x}")
        image[address : address + len(expected)] = replacement


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--toolchain-bin", type=Path, help="Directory containing AVR GNU binutils")
    args = parser.parse_args()
    if args.original.resolve() == args.output.resolve():
        parser.error("Output must be a separate file")
    output = build(args.original.read_bytes(), args.toolchain_bin)
    with args.output.open("xb") as target:
        target.write(output)
    print(f"{hashlib.sha256(output).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()

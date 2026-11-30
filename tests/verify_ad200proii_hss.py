"""Compare factory and patched wireless TTL flash paths in Unicorn."""

import argparse
from itertools import product
from pathlib import Path
from struct import pack

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
    UC_CPU_ARM_CORTEX_M4,
)


FLASH = 0x0800C000
RAM = 0x20000000
RETURN = FLASH + 0x5F000
MOCK_TIMER = 0x40010000
RECEIVE_HANDLERS = (0xA930, 0xB994)
OUTPUT_TRACE = {0xDA44, 0xDA78, 0xDA80, 0xDA88, 0xDB70, 0xDBD2, 0x1120, 0xA724}
# Skip busy waits and helpers for timer channels, power management, and UI.
STUBBED_HELPERS = {0x11924, 0x11962, 0x5B60, 0x5D4C, 0x6474, 0x6018, 0x2AE34}


def simulate(image, handler, head, subtype, hss, ttl_power):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
    cpu.mem_map(FLASH, 0x60000)
    cpu.mem_map(0x10000000, 0x10000)
    cpu.mem_map(RAM, 0x20000)
    cpu.mem_map(MOCK_TIMER, 0x20000)
    cpu.mem_write(FLASH, image)
    cpu.reg_write(UC_ARM_REG_SP, 0x1000F000)
    cpu.mem_write(RAM + 0x18, b"\x0a")  # Receiving group.
    cpu.mem_write(RAM + 0x70, b"\x01")  # Receive protocol case.
    cpu.mem_write(RAM + 0x93, bytes((head,)))
    cpu.mem_write(RAM + 0x95, bytes((subtype,)))
    cpu.mem_write(RAM + 0x96C, pack("<I", MOCK_TIMER))

    trace = []
    timer_writes = []

    def record_code(cpu, address, _size, _data):
        offset = address - FLASH
        if offset in OUTPUT_TRACE:
            trace.append(offset)
        if offset in STUBBED_HELPERS:
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def record_timer_write(_cpu, _access, address, size, value, _data):
        timer_writes.append((address - MOCK_TIMER, size, value))

    cpu.hook_add(UC_HOOK_CODE, record_code)
    cpu.hook_add(
        UC_HOOK_MEM_WRITE, record_timer_write, begin=MOCK_TIMER, end=MOCK_TIMER + 0x34
    )

    def receive(command, argument):
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.reg_write(UC_ARM_REG_R0, 0x0A)
        cpu.reg_write(UC_ARM_REG_R1, command)
        cpu.reg_write(UC_ARM_REG_R2, argument)
        cpu.emu_start(FLASH + handler + 1, RETURN, count=50_000)
        assert cpu.reg_read(UC_ARM_REG_PC) == RETURN

    receive(0xB1, 0)  # TTL mode.
    receive(0xB3, hss)
    receive(0xB9, ttl_power)
    receive(0xB4, 2)  # Prepare to fire.
    assert cpu.mem_read(RAM + 0x42, 1)[0] == (0x1A if hss else 0x0A)
    cpu.mem_write(RAM + 0x48, b"\x01")  # Model the ready state after preparation.
    receive(0xB4, 9)
    return trace, timer_writes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("factory", type=Path)
    parser.add_argument("patched", type=Path)
    args = parser.parse_args()
    factory = args.factory.read_bytes()
    patched = args.patched.read_bytes()
    assert len(factory) == len(patched)
    assert [
        (i, before, after)
        for i, (before, after) in enumerate(zip(factory, patched))
        if before != after
    ] == [(0xDA78, 0x02, 0x7A)]

    head_ids = ((1, 1), (2, 2), (3, 3), (4, 4), (4, 0x44), (1, 6), (3, 7))
    checked = 0
    for handler, (head, subtype), hss, power in product(
        RECEIVE_HANDLERS, head_ids, (0, 1), (0x70, 0x80, 0xA0, 0xC0)
    ):
        before = simulate(factory, handler, head, subtype, hss, power)
        after = simulate(patched, handler, head, subtype, hss, power)
        case = (hex(handler), head, subtype, hss, power)
        assert 0xDA44 in before[0] and 0xDA44 in after[0], case
        if head == 4 and hss:
            assert 0xDA80 in before[0] and not before[1], case
            assert 0x1120 in after[0] and 0xA724 in after[0], case
            assert 0xDA80 not in after[0], case
            assert [offset for offset, _, _ in after[1]] == [0x2C, 0x24, 0x34] + [
                0x2C, 0x34
            ] * 100, case
            period = after[1][0][2]
            assert all(0 < value < period for offset, _, value in after[1] if offset == 0x34), case
        else:
            assert before == after, case
            assert bool(after[1]) == bool(hss), case
        checked += 1
    print(f"{checked} wireless TTL cases passed")


if __name__ == "__main__":
    main()

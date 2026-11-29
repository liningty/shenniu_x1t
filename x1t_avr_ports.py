"""Relocated AVR hooks for the Canon V27 and Sony V19 transmitters."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Port:
    header: bytes
    assembly: str
    hooks: dict


# The new M-only stop is reached with C.Fn-05 set to the stock 1/256 option.
# The coarse power stays at the model's 1/256 setting for stock Multi use.
COMMON = r"""
.equ GLYPH_L, 0x40
.equ GLYPH_O, 0x13

.text
power_limit:
    push r19
    ldi r24, STOCK_128
    lds r19, OPTION
    cpi r19, 1
    brne limit_done
    ldi r24, STOCK_256
    lds r19, MULTI
    tst r19
    brne limit_done
    ldi r24, LOW
limit_done:
    pop r19
    ret

; For an adjustment, preserve its current power and group index in r24.
can_extend:
    push r19
    lds r19, OPTION
    cpi r19, 1
    brne extend_done
    lds r19, MULTI
    tst r19
extend_done:
    pop r19
    ret

wire_low:
    rcall power_limit
    cpi r24, LOW
    breq wire_512
    cpi r24, STOCK_256
    ldi r24, 0x46
    brne wire_done
    ldi r24, 0x50
wire_done:
    ret
wire_512:
    ldi r24, 0x5a
    ret

legacy_floor:
    rcall power_limit
    cpi r24, LOW
    brne legacy_done
    ldi r24, STOCK_256
legacy_done:
    ret

save_single:
    sts POWER, r24
    cpi r24, STOCK_128
    breq save_single_whole
    ldi r24, COARSE_256
save_single_whole:
    sts POWER_WHOLE, r24
    ret

.macro single_brighter name, resume, commit
\name:
    cpi r30, LOW
    brne 1f
    rcall legacy_floor
    rcall save_single
    jmp \commit
1:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp \resume
.endm

.macro single_dimmer name, resume, commit
\name:
    cpi r30, STOCK_256
    breq 2f
    cpi r30, LOW
    brne 3f
    rcall can_extend
    breq 1f
    rcall legacy_floor
    rjmp 4f
2:
    rcall can_extend
    brne 3f
1:
    ldi r24, LOW
4:
    rcall save_single
    jmp \commit
3:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp \resume
.endm

group_dimmer:
    cpi r30, STOCK_256
    breq group_try_low
    cpi r30, LOW
    brne group_dim_stock
    rcall can_extend
    breq group_dim_low
    rcall group_floor
    rjmp save_group
group_try_low:
    rcall can_extend
    brne group_dim_stock
group_dim_low:
    ldi r18, LOW
    rjmp save_group
group_dim_stock:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp GROUP_DIM_RESUME

group_floor:
    push r24
    rcall legacy_floor
    mov r18, r24
    pop r24
    ret

save_group:
    st X, r18
    movw r30, r20
    add r30, r24
    adc r31, r25
    cpi r18, STOCK_128
    breq save_group_whole
    ldi r18, COARSE_256
save_group_whole:
    st Z, r18
    ret

; Preserve the vendor's complete digit renderer and supply only the L segments.
.macro glyph name, resume, segments
\name:
    cpi r24, GLYPH_L
    breq 1f
    andi r24, 0x1f
    mov r30, r24
    jmp \resume
1:
    ldi r28, 0xa1
    jmp \segments
.endm

.macro eeprom_power name, check, resume, accept
\name:
    cpi r24, LOW
    breq 1f
    cpi r30, \check
    cpc r31, r1
    jmp \resume
1:
    jmp \accept
.endm
"""


CANON = r"""
.equ OPTION, 0x23a3
.equ MULTI, 0x23a2
.equ POWER, 0x23be
.equ POWER_WHOLE, 0x23db
.equ STOCK_128, 0x38
.equ STOCK_256, 0x40
.equ COARSE_256, 0x38
.equ LOW, 0x46
.equ GROUP_DIM_RESUME, 0x70ea

wire:
    cpi r24, LOW
    breq wire_low
    mov r30, r24
    ldi r31, 0
    jmp 0xa498

single_brighter brighten_a, 0x7902, 0x7aae
single_brighter brighten_b, 0x7bb2, 0x7d5e
single_dimmer dim_a, 0x8712, 0x8902
single_dimmer dim_b, 0x8a06, 0x8bf6

group_brighter:
    movw r30, r22
    ld r16, Z
    cpi r16, LOW
    breq group_bright_low
    jmp 0x6f1a
group_bright_low:
    movw r26, r22
    rcall group_floor
    rcall save_group
    jmp 0x70d2

limit_a:
    rcall power_limit
    jmp 0x8e16
limit_b:
    rcall power_limit
    jmp 0x8e7e
limit_all:
    rcall power_limit
    mov r20, r24
    jmp 0x8f2a

display_a:
    cpi r30, LOW
    brne display_a_stock
    rcall power_limit
    cpi r24, LOW
    brne display_a_clamped
    mov r15, r1
    ldi r16, GLYPH_O
    ldi r17, GLYPH_L
    jmp 0x3e22
display_a_clamped:
    mov r30, r24
display_a_stock:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp 0x3ce8

display_b:
    cpi r30, LOW
    brne display_b_stock
    rcall power_limit
    cpi r24, LOW
    brne display_b_clamped
    mov r14, r1
    ldi r16, GLYPH_O
    mov r15, r16
    ldi r16, GLYPH_L
    jmp 0x4172
display_b_clamped:
    mov r30, r24
display_b_stock:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp 0x3fc2

glyph digit, 0x1e12, 0x1e1a
glyph digit_legacy, 0x1e98, 0x1ea0
glyph digit_compact, 0x1f34, 0x1f3c

eeprom_power load_a, 0x41, 0x5892, 0x589c
eeprom_power load_all, 0x41, 0x5a06, 0x5a10
load_b:
    cpi r24, LOW
    breq load_b_valid
    cpi r24, 0x28
    breq load_b_valid
    jmp 0x5bac
load_b_valid:
    jmp 0x5bc8
"""

SONY = r"""
.equ OPTION, 0x21ee
.equ MULTI, 0x21ed
.equ POWER, 0x2216
.equ POWER_WHOLE, 0x222d
.equ STOCK_128, 0x2a
.equ STOCK_256, 0x30
.equ COARSE_256, 0x30
.equ LOW, 0x36
.equ GROUP_DIM_RESUME, 0x53c2

wire:
    cpi r24, LOW
    breq wire_low
    mov r30, r24
    ldi r31, 0
    jmp 0x7ac6

wire_alternate:
    cpi r24, LOW
    breq wire_low
    cpi r24, 0xff
    breq wire_alternate_off
    jmp 0x760c
wire_alternate_off:
    jmp 0x7682

single_brighter brighten_a, 0x5b7e, 0x5cf0
single_brighter brighten_b, 0x5d62, 0x5ee8
single_dimmer dim_a, 0x673a, 0x68c0
single_dimmer dim_b, 0x6932, 0x6ab8

group_brighter:
    ld r16, X
    ldi r17, 0
    cpi r16, LOW
    breq group_bright_low
    jmp 0x52bc
group_bright_low:
    rcall group_floor
    rcall save_group
    jmp 0x53ac

limit_a:
    rcall power_limit
    push r18
    ld r18, X
    cp r18, r24
    mov r24, r18
    pop r18
    jmp 0x6b30
limit_all:
    rcall power_limit
    mov r26, r24
    jmp 0x6d46

display_a:
    cpi r30, LOW
    brne display_a_stock
    rcall power_limit
    cpi r24, LOW
    brne display_a_clamped
    ldi r17, 0
    ldi r16, GLYPH_O
    ldi r29, GLYPH_L
    jmp 0x2588
display_a_clamped:
    mov r30, r24
display_a_stock:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp 0x24ae

display_b:
    cpi r30, LOW
    brne display_b_stock
    rcall power_limit
    cpi r24, LOW
    brne display_b_clamped
    ldi r17, 0
    ldi r29, GLYPH_O
    ldi r28, GLYPH_L
    jmp 0x28dc
display_b_clamped:
    mov r30, r24
display_b_stock:
    cpi r30, STOCK_256 + 1
    cpc r31, r1
    jmp 0x2802

glyph digit, 0x1016, 0x101e

load_a:
    cpi r24, 0x2c
    breq load_a_valid
    cpi r24, 0x2e
    breq load_a_valid
    cpi r24, STOCK_256
    breq load_a_valid
    cpi r24, LOW
    breq load_a_valid
    cpi r30, 0x2b
    cpc r31, r1
    jmp 0x402e
load_a_valid:
    jmp 0x4038
load_whole:
    cpi r24, STOCK_256
    breq load_whole_valid
    cpi r24, STOCK_128
    breq load_whole_valid
    jmp 0x40a6
load_whole_valid:
    jmp 0x40ac
"""


PORTS = {
    # Each profile is selected by the exact vendor package digest, not its filename.
    "a7cc725f0348a013b4255d6e89c6732076720f747b468e93a01958361547c21b": Port(
        b"X1T-C\0", COMMON + CANON, {
            0x1E0E: "digit",
            0x1E94: "digit_legacy",
            0x1F30: "digit_compact",
            0x3CE4: "display_a",
            0x3FBE: "display_b",
            0x588E: "load_a",
            0x5A02: "load_all",
            0x5BA8: "load_b",
            0x6F16: "group_brighter",
            0x70E6: "group_dimmer",
            0x78FE: "brighten_a",
            0x7BAE: "brighten_b",
            0x870E: "dim_a",
            0x8A02: "dim_b",
            0x8E08: "limit_a",
            0x8E70: "limit_b",
            0x8F1C: "limit_all",
            0xA494: "wire",
        }
    ),
    "133ae9603a415bfd85f312c22636fd513c5b689a5406618921795edfd733d0de": Port(
        b"X1T-S\0", COMMON + SONY, {
            0x1012: "digit",
            0x24AA: "display_a",
            0x27FE: "display_b",
            0x402A: "load_a",
            0x40A2: "load_whole",
            0x52B8: "group_brighter",
            0x53BE: "group_dimmer",
            0x5B7A: "brighten_a",
            0x5D5E: "brighten_b",
            0x6736: "dim_a",
            0x692E: "dim_b",
            0x6B2C: "limit_a",
            0x6D38: "limit_all",
            0x7608: "wire_alternate",
            0x7AC2: "wire",
        }
    ),
}

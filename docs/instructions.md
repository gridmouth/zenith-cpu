# Zenith CPU Instruction Reference

Reference for all instructions implemented in `zenith.circ`, `tools/gen_microcode.py`, and `tools/asm.py`. See [isa.md](isa.md) for control signal tables and [architecture.md](architecture.md) for hardware details.

## Basics

- Byte order: little-endian for 16-bit addresses (`addr_lo` first, `addr_hi` second).
- Assembler helpers (`tools/asm.py`):
  - `<label` / `>label`: low/high byte of a 16-bit symbol or value.
  - `.equ NAME, value`: named constants.
  - `.word v1, v2, ...`: little-endian 16-bit words.
  - `.include "file.asm"`: includes another source file.
  - `.asciiz "text"`: null-terminated ASCII string with `\n`, `\r`, `\t`, `\\`, `\"`, `\0` escapes.
  - `'c'`: 7-bit ASCII character literal.
- Registers: `R0-R7` (3 bits each). `R6:R7` (`HL`) acts as the 16-bit pointer pair for indirect and indexed instructions.
- `OPR8` operand byte: bits `[7:5]` = `RD`, bits `[4:2]` = `RS`, bits `[1:0]` = `MODE` (`00`).
- Flags: `Z` (zero), `N` (negative / bit 7), `C` (carry, or not-borrow on subtract), `V` (signed overflow).

## 1. Control

### `NOP` (No Operation)
- Opcode `0x00`, 1 byte (`[0x00]`), 2 cycles (`T0-T1`), keeps flags.
- Advances `PC16` by 1 and does nothing else. Useful for padding or zero-filled memory.
- Steps: `T0` fetch `IR`, `PC++`. `T1` `STEP_RST = 1`.
  ```asm
  NOP
  ```

### `HLT` (Halt)
- Opcode `0x01`, 1 byte (`[0x01]`), 2 cycles (`T0-T1`), keeps flags.
- Sets `ClockReset.HALT = 1` and stops the CPU clock until `RESET` is pulsed.
- Steps: `T0` fetch `IR`, `PC++`. `T1` `HALT = 1` (`STEP_RST` stays `0`).
  ```asm
  HLT
  ```

## 2. Data Movement

### `MOV Rd, Rs`
- Opcode `0x10`, 2 bytes (`[0x10, OPR8(Rd, Rs)]`), 3 cycles (`T0-T2`), keeps flags.
- Copies `Rs` into `Rd`. `Rs` stays unchanged.
- Steps: `T0` fetch `IR`, `PC++`. `T1` fetch `OPR8`, `PC++`. `T2` `RD_A_SEL = 1`, `ALU_OP = 0xF` (`PASS A`), `WB_SEL = 0`, `WE = 1`, `STEP_RST = 1`.
  ```asm
  MOV R3, R0
  ```

### `LDI Rd, imm8`
- Opcode `0x11`, 3 bytes (`[0x11, OPR8(Rd, 0), imm8]`), 3 cycles (`T0-T2`), keeps flags.
- Loads the constant byte `imm8` into `Rd`.
- Steps: `T0` fetch `IR`, `PC++`. `T1` fetch `OPR8`, `PC++`. `T2` read `Mem[PC]` onto `DATA_BUS`, `WB_SEL = 1`, `WE = 1`, `PC_INC = 1`, `STEP_RST = 1`.
  ```asm
  LDI R0, 0x00
  LDI R1, 5
  LDI R2, 0xAA
  ```

### `LD Rd, [addr16]`
- Opcode `0x12`, 4 bytes (`[0x12, OPR8(Rd, 0), addr_lo, addr_hi]`), 5 cycles (`T0-T4`), keeps flags.
- Reads one byte from ROM, RAM, or MMIO (`0xFE00-0xFFFF`) at `addr16` into `Rd`.
- Steps: `T0` fetch `IR`, `PC++`. `T1` fetch `OPR8`, `PC++`. `T2` load `MAR_LO = [PC]`, `PC++`. `T3` load `MAR_HI = [PC]`, `PC++`. `T4` `MAR_OE_N = 0`, `MEM_OE_N = 0`, `WB_SEL = 1`, `WE = 1`, `STEP_RST = 1`.
  ```asm
  LD R4, [0x4000]
  LD R1, [0xFE01]
  ```

### `ST [addr16], Rs`
- Opcode `0x13`, 4 bytes (`[0x13, OPR8(0, Rs), addr_lo, addr_hi]`), 5 cycles (`T0-T4`), keeps flags.
- Writes `Rs` to RAM or MMIO (`0xFE00-0xFFFF`) at `addr16`. Writes to ROM (`0x0000-0x3FFF`) are ignored.
- Steps: `T0` fetch `IR`, `PC++`. `T1` fetch `OPR8`, `PC++`. `T2` load `MAR_LO = [PC]`, `PC++`. `T3` load `MAR_HI = [PC]`, `PC++`. `T4` `MAR_OE_N = 0`, `RD_A_SEL = 1`, `ALU_OP = 0xF`, `ALU_OE_N = 0`, `MEM_WE_N = 0`, `STEP_RST = 1`.
  ```asm
  ST [0x4000], R0
  ST [0xFE00], R0
  ```

## 3. ALU, Logic, Shifts, and Compare

All opcodes in `0x20-0x2F` are 2 bytes (`[opcode, OPR8(Rd, Rs)]`) and take 3 cycles:
- `T0`: fetch `IR`, `PC++`.
- `T1`: fetch `OPR8`, `PC++`.
- `T2`: run `ALU8` with `RD_A_SEL = 0` (`A = Rd`, `B = Rs`), write back (`WB_SEL = 0`, `WE = 1`, except `CMP` where `WE = 0`), update the listed flags, set `STEP_RST = 1`.

### 3.1 Arithmetic (`Z, N, C, V`)

| Mnemonic | Opcode | Syntax | Operation | Notes |
|---|---|---|---|---|
| `ADD` | `0x20` | `ADD Rd, Rs` | `Rd = Rd + Rs` | `C = 1` on unsigned overflow (`> 0xFF`) |
| `SUB` | `0x21` | `SUB Rd, Rs` | `Rd = Rd - Rs` | `A + ~B + 1`, `C = 1` means no borrow (`Rd >= Rs` unsigned) |
| `ADC` | `0x2B` | `ADC Rd, Rs` | `Rd = Rd + Rs + C` | High byte of multi-byte add |
| `SBC` | `0x2C` | `SBC Rd, Rs` | `Rd = Rd - Rs - ~C` | High byte of multi-byte subtract |

```asm
ADD R0, R2
ADC R1, R3
```

### 3.2 Bitwise Logic (`Z, N`, keeps `C, V`)

| Mnemonic | Opcode | Syntax | Operation | Notes |
|---|---|---|---|---|
| `AND` | `0x22` | `AND Rd, Rs` | `Rd = Rd & Rs` | Mask bits |
| `OR` | `0x23` | `OR Rd, Rs` | `Rd = Rd \| Rs` | Set bits |
| `XOR` | `0x24` | `XOR Rd, Rs` | `Rd = Rd ^ Rs` | Toggle bits or clear (`XOR R0, R0`) |
| `NOT` | `0x25` | `NOT Rd` | `Rd = ~Rd` | `RS` ignored (encoded as `0`) |

```asm
AND R0, R1
NOT R0
```

### 3.3 Shifts and Rotates (`Z, N, C`, keeps `V`)

`RS` is ignored (encoded as `0`).

| Mnemonic | Opcode | Syntax | Operation | New `C` |
|---|---|---|---|---|
| `SHL` | `0x26` | `SHL Rd` | Logical shift left (shifts `0` into bit 0) | Old `bit 7` |
| `SHR` | `0x27` | `SHR Rd` | Logical shift right (shifts `0` into bit 7) | Old `bit 0` |
| `ASR` | `0x28` | `ASR Rd` | Arithmetic shift right (keeps `bit 7`) | Old `bit 0` |
| `RCL` | `0x29` | `RCL Rd` | Rotate left through `C` (old `C` enters bit 0) | Old `bit 7` |
| `RCR` | `0x2A` | `RCR Rd` | Rotate right through `C` (old `C` enters bit 7) | Old `bit 0` |

```asm
SHL R0
RCL R1
```

### 3.4 Increment, Decrement, and Compare

| Mnemonic | Opcode | Syntax | Operation | Flags | Notes |
|---|---|---|---|---|---|
| `INC` | `0x2D` | `INC Rd` | `Rd = Rd + 1` | `Z, N, V` (keeps `C`) | Keeps `C` for multi-byte loops |
| `DEC` | `0x2E` | `DEC Rd` | `Rd = Rd - 1` | `Z, N, V` (keeps `C`) | Sets `Z = 1` at `0x00` |
| `CMP` | `0x2F` | `CMP Rd, Rs` | `Rd - Rs` | `Z, N, C, V` | Does not write `Rd` (`WE = 0`) |

```asm
CMP R3, R4
JZ equal_label
```

## 4. Jumps and Branches

All opcodes in `0x30-0x3E` are 3 bytes (`[opcode, addr_lo, addr_hi]`), take 4 cycles, and keep all flags:
- `T0`: fetch `IR`, `PC++`.
- `T1`: load `MAR_LO = [PC]`, `PC++`.
- `T2`: load `MAR_HI = [PC]`, `PC++`.
- `T3`: `MAR_OE_N = 0`, `BRANCH_EN = 1`, `STEP_RST = 1`. `BranchCond` checks `IR_OUT[3:0]` against `Flags4` and pulls `PC16.PC_LOAD_N = 0` only if the condition holds.

| Mnemonic | Opcode | Condition | Meaning after `CMP Rd, Rs` |
|---|---|---|---|
| `JMP addr16` | `0x30` | Always (`1`) | Unconditional jump |
| `JZ` / `JE addr16` | `0x31` | `Z == 1` | Zero / equal |
| `JNZ` / `JNE addr16` | `0x32` | `Z == 0` | Non-zero / not equal |
| `JC` / `JAE addr16` | `0x33` | `C == 1` | Carry set / unsigned `>=` |
| `JNC` / `JB addr16` | `0x34` | `C == 0` | Carry clear / unsigned `<` |
| `JN addr16` | `0x35` | `N == 1` | Negative (`bit 7 == 1`) |
| `JNN addr16` | `0x36` | `N == 0` | Non-negative (`bit 7 == 0`) |
| `JV addr16` | `0x37` | `V == 1` | Signed overflow |
| `JNV addr16` | `0x38` | `V == 0` | No signed overflow |
| `JL addr16` | `0x39` | `N ^ V == 1` | Signed `<` |
| `JGE addr16` | `0x3A` | `N ^ V == 0` | Signed `>=` |
| `JLE addr16` | `0x3B` | `Z \| (N ^ V) == 1` | Signed `<=` |
| `JG addr16` | `0x3C` | `~Z & ~(N ^ V) == 1` | Signed `>` |
| `JBE addr16` | `0x3D` | `Z \| ~C == 1` | Unsigned `<=` |
| `JA addr16` | `0x3E` | `~Z & C == 1` | Unsigned `>` |

```asm
loop:
    ADD R0, R1
    DEC R1
    JNZ loop
```

## 5. Stack and Subroutines

`SP16` is a full-descending stack pointer. Initializing with `LDSP 0xFE00` puts the first pushed byte at `0xFDFF` (just below MMIO). All stack and subroutine instructions preserve `Flags4`.

### `LDSP addr16`
- Opcode `0x43`, 3 bytes (`[0x43, addr_lo, addr_hi]`), 4 cycles (`T0-T3`).
- Loads `addr16` into `SP16`.
- Steps: `T0` fetch `IR`. `T1` load `MAR_LO = [PC]`. `T2` load `MAR_HI = [PC]`. `T3` `SP_LOAD_N = 0`, `STEP_RST = 1`.
  ```asm
  LDSP 0xFE00
  ```

### `PUSH Rs`
- Opcode `0x41`, 2 bytes (`[0x41, OPR8(0, Rs)]`), 4 cycles (`T0-T3`).
- Decrements `SP16` by 1 and stores `Rs` at `Mem[SP16]`.
- Steps: `T0` fetch `IR`. `T1` fetch `OPR8`. `T2` `SP_DOWN = 1`. `T3` `SP_OE_N = 0`, `RD_A_SEL = 1`, `ALU_OP = 0xF`, `ALU_OE_N = 0`, `MEM_WE_N = 0`, `STEP_RST = 1`.
  ```asm
  PUSH R4
  ```

### `POP Rd`
- Opcode `0x42`, 2 bytes (`[0x42, OPR8(Rd, 0)]`), 4 cycles (`T0-T3`).
- Loads `Mem[SP16]` into `Rd` and increments `SP16` by 1.
- Steps: `T0` fetch `IR`. `T1` fetch `OPR8`. `T2` `SP_OE_N = 0`, `MEM_OE_N = 0`, `WB_SEL = 1`, `WE = 1`. `T3` `SP_UP = 1`, `STEP_RST = 1`.
  ```asm
  POP R4
  ```

### `CALL addr16`
- Opcode `0x40`, 3 bytes (`[0x40, addr_lo, addr_hi]`), 8 cycles (`T0-T7`). Ends in nibble `0` so `BranchCond` evaluates Always.
- Pushes the return address (`PC_HI`, then `PC_LO`) and jumps to `addr16`.
- Steps: `T0` fetch `IR`. `T1-T2` load `MAR = addr16`. `T3` `SP--`. `T4` store `Mem[SP] = PC_HI`. `T5` `SP--`. `T6` store `Mem[SP] = PC_LO`. `T7` `MAR_OE_N = 0`, `BRANCH_EN = 1`, `STEP_RST = 1`.
  ```asm
  CALL my_func
  ```

### `RET`
- Opcode `0x70`, 1 byte (`[0x70]`), 6 cycles (`T0-T5`). Ends in nibble `0` so `BranchCond` evaluates Always.
- Pops `PC_LO` and `PC_HI` into `MAR16` and jumps back to the caller.
- Steps: `T0` fetch `IR`. `T1` load `MAR_LO = Mem[SP]`. `T2` `SP++`. `T3` load `MAR_HI = Mem[SP]`. `T4` `SP++`. `T5` `MAR_OE_N = 0`, `BRANCH_EN = 1`, `STEP_RST = 1`.
  ```asm
  my_func:
      PUSH R4
      ADD R0, R4
      POP R4
      RET
  ```

### `LDSP_HL`
- Opcode `0x44`, 1 byte (`[0x44]`), 4 cycles (`T0-T3`), keeps flags.
- Copies `R6:R7` (`HL`) into `SP16`, staged through `MAR16`.
- Steps: `T0` fetch `IR`. `T1` load `MAR_LO = HL_LO`. `T2` load `MAR_HI = HL_HI`. `T3` `SP_LOAD_N = 0`, `STEP_RST = 1`.
  ```asm
  LDI R6, 0x00
  LDI R7, 0xFE
  LDSP_HL
  ```

### `ADDSP imm8`
- Opcode `0x45`, 2 bytes (`[0x45, imm8]`), 5 cycles (`T0-T4`), keeps flags.
- Adds sign-extended `imm8` (`-128..+127`) to `SP16`, staged through `MAR16`.
- Steps: `T0` fetch `IR`. `T1` fetch `TMP8`. `T2` load `MAR_LO = (SP + sext(TMP))_LO`. `T3` load `MAR_HI = (SP + sext(TMP))_HI`. `T4` `SP_LOAD_N = 0`, `STEP_RST = 1`.
  ```asm
  ADDSP -4
  ADDSP 4
  ```

### `RDSPL Rd` and `RDSPH Rd`
- `RDSPL`: opcode `0x46`, 2 bytes (`[0x46, OPR8(Rd, 0)]`), 3 cycles (`T0-T2`), keeps flags. Loads `SP_OUT[7:0]` into `Rd`.
- `RDSPH`: opcode `0x47`, 2 bytes (`[0x47, OPR8(Rd, 0)]`), 3 cycles (`T0-T2`), keeps flags. Loads `SP_OUT[15:8]` into `Rd`.
- Steps: `T0` fetch `IR`. `T1` fetch `OPR8`. `T2` `EA_LO_OE_N = 0` or `EA_HI_OE_N = 0`, `WB_SEL = 1`, `WE = 1`, `STEP_RST = 1`.
  ```asm
  RDSPL R6
  RDSPH R7
  ```

## 6. Indirect, Indexed, and Stack-Relative Addressing

`EA16` computes `SP_OUT` or `HL_OUT` (`{R7, R6}`) plus an optional unsigned 8-bit offset (`0..255`). All seven instructions keep `Flags4`.

| Mnemonic | Opcode | Format | Bytes | Cycles | Operation |
|---|---|---|---:|---:|---|
| `LDP Rd, [R6:R7]` | `0x50` | `[0x50, OPR8(Rd, 0)]` | 2 | 3 | `Rd = Mem[R6:R7]` |
| `STP [R6:R7], Rs` | `0x51` | `[0x51, OPR8(0, Rs)]` | 2 | 3 | `Mem[R6:R7] = Rs` |
| `LDS Rd, [SP+imm8]` | `0x52` | `[0x52, OPR8(Rd, 0), imm8]` | 3 | 4 | `Rd = Mem[SP + zext(imm8)]` |
| `STS [SP+imm8], Rs` | `0x53` | `[0x53, OPR8(0, Rs), imm8]` | 3 | 4 | `Mem[SP + zext(imm8)] = Rs` |
| `LDX Rd, [R6:R7+imm8]` | `0x54` | `[0x54, OPR8(Rd, 0), imm8]` | 3 | 4 | `Rd = Mem[R6:R7 + zext(imm8)]` |
| `STX [R6:R7+imm8], Rs` | `0x55` | `[0x55, OPR8(0, Rs), imm8]` | 3 | 4 | `Mem[R6:R7 + zext(imm8)] = Rs` |
| `JMP_HL` | `0x80` | `[0x80]` | 1 | 2 | `PC = R6:R7` |

```asm
LDI R6, <target
LDI R7, >target
LDP R0, [R6:R7]
LDX R1, [R6:R7+4]
STS [SP+0], R1
JMP_HL
```

## 7. Immediate ALU

All six instructions are 3 bytes (`[opcode, OPR8(Rd, 0), imm8]`) and take 4 cycles (`T0-T3`): fetch `IR`, fetch `OPR8`, fetch `TMP8`, then execute `ALU8` with `ALU_B_SEL = 1` (`B = TMP_OUT`).

| Mnemonic | Opcode | Operation | Flags |
|---|---|---|---|
| `ADDI Rd, imm8` | `0x60` | `Rd = Rd + imm8` | `Z, N, C, V` |
| `SUBI Rd, imm8` | `0x61` | `Rd = Rd - imm8` | `Z, N, C, V` |
| `ANDI Rd, imm8` | `0x62` | `Rd = Rd & imm8` | `Z, N` |
| `ORI Rd, imm8` | `0x63` | `Rd = Rd \| imm8` | `Z, N` |
| `XORI Rd, imm8` | `0x64` | `Rd = Rd ^ imm8` | `Z, N` |
| `CMPI Rd, imm8` | `0x65` | `Rd - imm8` (flags only, `WE = 0`) | `Z, N, C, V` |

```asm
ANDI R1, 0x02
CMPI R0, 0x00
JZ done
```

## 8. Interrupts and Flags

The flags byte pushed onto and popped from the stack uses the layout `{0000, V, C, N, Z}` (`bit 0 = Z`, `bit 1 = N`, `bit 2 = C`, `bit 3 = V`, upper nibble `0`).

Fixed vectors:
- `0x0000`: reset entry
- `0x0004`: hardware `IRQ` handler
- `0x0008`: software `SWI` handler

| Mnemonic | Opcode | Bytes | Cycles | Flags | Operation |
|---|---|---:|---:|---|---|
| `CLI` | `0x02` | 1 | 2 | keep | Clear interrupt enable (`IE = 0`) |
| `SEI` | `0x03` | 1 | 2 | keep | Set interrupt enable (`IE = 1`) |
| `PUSHF` | `0x06` | 1 | 3 | keep | `SP--`, store `Mem[SP] = FLAGS` |
| `POPF` | `0x07` | 1 | 3 | `Z, N, C, V` | Load `FLAGS = Mem[SP]`, `SP++` |
| `SWI` | `0x90` | 1 | 8 | keep | Set `IE = 0`, push `PC_HI`, `PC_LO`, `FLAGS`, jump to `0x0008` |
| `IRET` | `0xA0` | 1 | 8 | `Z, N, C, V` | Pop `FLAGS`, `PC_LO`, `PC_HI`, set `IE = 1`, return to caller |

When `IRQ = 1` and `IE = 1` at the start of `T0`, `IntUnit` forces opcode `0xF0` into `IR8`, suppresses `PC_INC`, clears `IE`, pushes `PC_HI`, `PC_LO`, and `FLAGS`, and jumps to `0x0004`. Save any general-purpose registers modified inside an interrupt handler and return with `IRET`.

```asm
.org 0x0000
    JMP start
.org 0x0004
    JMP irq_handler
.org 0x0008
    JMP swi_handler

irq_handler:
    PUSH R0
    LDI R0, 0xA5
    ST [0x4101], R0
    POP R0
    IRET
```

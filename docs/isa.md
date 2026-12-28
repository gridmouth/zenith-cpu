# Zenith CPU ISA and Micro-Step Spec

Instruction set and micro-step specification for Zenith ([zenith.circ](../zenith.circ), 30 circuits, `tools/gen_microcode.py`, and `tools/asm.py`).

## 1. Hardware Baseline (`zenith.circ`)

| Subsystem | Subcircuit | Facts |
|---|---|---|
| Architecture | `main` | 8-bit Von Neumann TTL CPU, 16-bit `ADDR[15:0]`, 8-bit `DATA_BUS[7:0]` |
| Registers | `RegFile8x8` | 8x 8-bit (`R0-R7`), 3-bit `W_ADDR`/`RD_A`/`RD_B`, `HL_OUT[15:0]` = `{R7, R6}`, active-high `WE`, async `RESET_N` |
| Program Counter | `PC16` | 16-bit `PC_OUT[15:0]` (4x `74161`), `PC_IN` from `ADDR`, `PC_INC` masked by `IntUnit`, active-low `PC_LOAD_N`/`RESET_N` |
| Stack Pointer | `SP16` | 16-bit full-descending (4x `74193`), `SP_IN` from `MAR16`, async `SP_LOAD_N`, active-high `SP_UP`/`SP_DOWN`/`RESET` |
| Memory Address Reg | `MAR16` | 16-bit `MAR_OUT[15:0]` (4x `74173`), byte loads via `MAR_LO_WE_N`/`MAR_HI_WE_N`, active-high `RESET` |
| Instruction Reg | `IR8` | 8-bit `IR_OUT[7:0]` (2x `74173`), `DATA_IN` from `Mux2x8` #3 (`0xF0` on `IRQ_TAKE`, else `DATA_BUS`), `IR_WE_N`, `RESET` |
| Operand Reg | `OPR8` | 8-bit operand latch (2x `74173`) plus `74157` mux for `RD_A_SEL`, `OPR_WE_N`, `RESET` |
| Temp / Imm Reg | `TMP8` | 8-bit `TMP_OUT[7:0]` (2x `74173`), feeds `ALU8.B` mux and `EA16` offset, `TMP_WE_N`, `RESET` |
| Effective Address | `EA16` | 16-bit combinational adder (4x `74157`, 3x `7408`, 4x `74283`), `SP` or `HL` plus optional zero/sign-extended `TMP8` |
| Step Counter | `SC3` | 3-bit `STEP[2:0]` (`T0-T7`, 74161), sync `STEP_RST`, async `RESET` |
| Flags | `Flags4` | `Z_Q`, `N_Q`, `C_Q`, `V_Q` (3x `74173`, 1x `74157`), `FLAGS_OUT = {0000, V_Q, C_Q, N_Q, Z_Q}`, `FLAG_WE_N`/`EN_*_N`, `RESET` |
| Interrupt Controller | `IntUnit` | 1-bit `IE_Q` (74173), asserts `IRQ_TAKE` on `T0` when `IE_Q & IRQ_IN = 1`, masks `PC_INC`, `VEC_ADDR` (`0x0004` or `0x0008`) |
| Memory and MMIO | `Mem64K`, `IODecoder`, `ConsoleIO` | `0x0000-0x3FFF` ROM (`EEPROM_28C256`), `0x4000-0xFDFF` RAM (`SRAM_64K`), `0xFE00-0xFFFF` MMIO (`ConsoleIO` at `0xFE00-0xFE03`) |
| Bus Drivers | `Buf16` (5x), `Buf8` (6x) | `ADDR` driven by `PC16` (`PC_OE_N`), `MAR16` (`MAR_OE_N`), `SP16` (`SP_OE_N`), `EA16` (`EA_OE_N`), or `IntUnit.VEC_ADDR` (`VEC_OE_N`). `DATA_BUS` driven by `Mem64K` (`MEM_OE_N`), `ConsoleIO` (`CON_OE_N`), `ALU8` (`ALU_OE_N`), `PC_LO`/`PC_HI`, `EA_LO`/`EA_HI`, or `Flags4.FLAGS_OUT` (`FLAGS_OE_N`). |
| Contention Rules | `main` | `ADDR` drivers (`PC_OE_N`, `MAR_OE_N`, `SP_OE_N`, `EA_OE_N`, `VEC_OE_N`) and `DATA_BUS` drivers (`MEM_OE_N`, `ALU_OE_N`, `PC_LO_OE_N`, `PC_HI_OE_N`, `EA_LO_OE_N`, `EA_HI_OE_N`, `FLAGS_OE_N`) are mutually exclusive via `2x 74138` in `ControlUnit`. `BRANCH_EN = 1` requires an active `ADDR` driver. Never assert `DATA_SRC = DATA_MEM` with `MEM_WE_N = 0`, `SP_UP = 1` with `SP_DOWN = 1`, or `IE_SET = 1` with `IE_CLR = 1`. |

## 2. `ALU8` Operation Map

`ALU8_Flags` always outputs combinational `Z = (RESULT == 0x00)` and `N = RESULT[7]`. `Flags4` only latches flags when `FLAG_WE_N = 0` and that flag group's enable (`EN_ZN_N`, `EN_C_N`, `EN_V_N`) is `0`.

| `ALU8.OP` (hex) | `ALU8.OP` (bin) | Op | Expression | `C` Output | `V` Output | Latched Flags (`Flags4`) |
|---|---|---|---|---|---|---|
| `0x0` | `0000` | `ADD` | `A + B` | `C_ARITH` (carry out) | Signed overflow | `Z, N, C, V` |
| `0x1` | `0001` | `SUB` | `A + ~B + 1` (`A - B`) | `C_ARITH` (not-borrow) | Signed overflow | `Z, N, C, V` |
| `0x2` | `0010` | `AND` | `A & B` | `0` | ignored | `Z, N` (`EN_C_N=1`, `EN_V_N=1`) |
| `0x3` | `0011` | `OR` | `A \| B` | `0` | ignored | `Z, N` |
| `0x4` | `0100` | `XOR` | `A ^ B` | `0` | ignored | `Z, N` |
| `0x5` | `0101` | `NOT` | `~A` | `0` | ignored | `Z, N` |
| `0x6` | `0110` | `SHL` | `A << 1` (shifts `0` into bit 0) | `A7` | ignored | `Z, N, C` (`EN_V_N=1`) |
| `0x7` | `0111` | `SHR` | `A >> 1` logical (shifts `0` into bit 7) | `A0` | ignored | `Z, N, C` |
| `0x8` | `1000` | `ASR` | `A >> 1` arithmetic (keeps bit 7) | `A0` | ignored | `Z, N, C` |
| `0x9` | `1001` | `RCL` | Rotate left through `CIN` (`C_Q`) | `A7` | ignored | `Z, N, C` |
| `0xA` | `1010` | `RCR` | Rotate right through `CIN` (`C_Q`) | `A0` | ignored | `Z, N, C` |
| `0xB` | `1011` | `ADC` | `A + B + CIN` | `C_ARITH` (carry out) | Signed overflow | `Z, N, C, V` |
| `0xC` | `1100` | `SBC` | `A + ~B + CIN` (`A - B - ~C`) | `C_ARITH` (not-borrow) | Signed overflow | `Z, N, C, V` |
| `0xD` | `1101` | `INC` | `A + 1` | `C_ARITH` (carry out) | Signed overflow | `Z, N, V` (`EN_C_N=1`, keeps `C`) |
| `0xE` | `1110` | `DEC` | `A + 0xFF` (`A - 1`) | `C_ARITH` (not-borrow) | Signed overflow | `Z, N, V` (`EN_C_N=1`, keeps `C`) |
| `0xF` | `1111` | `PASS A` | `A` (passthrough for `MOV`, `ST`, `PUSH`) | `0` | ignored | none (`FLAG_WE_N=1`) |

## 3. Control Signals

`ControlUnit` packs all mutually exclusive `ADDR` and `DATA_BUS` drivers into two 3-bit fields on `ROM0`, decoded by two `74138` chips into active-low `*_OE_N` lines.

| Signal | Width | ROM / Bit | Target | Polarity | Idle |
|---|---:|---|---|---|---:|
| `ADDR_SRC` | 3 | `ROM0[2:0]` | `74138` #1 (`ADDR` drivers) | Encoded | `000` |
| `DATA_SRC` | 3 | `ROM0[5:3]` | `74138` #2 (`DATA_BUS` drivers) | Encoded | `000` |
| `MEM_WE_N` | 1 | `ROM0[6]` | `Mem64K.MEM_WE_N`, `ConsoleIO.MEM_WE_N` | Active-low | `1` |
| `VEC_SEL` | 1 | `ROM0[7]` | `IntUnit.VEC_SEL` (`0`=`0x0004`, `1`=`0x0008`) | Select | `0` |
| `MAR_HI_WE_N` | 1 | `ROM1[0]` | `MAR16.MAR_HI_WE_N` | Active-low | `1` |
| `FLAG_WE_N` | 1 | `ROM1[1]` | `Flags4.FLAG_WE_N` | Active-low | `1` |
| `EN_ZN_N` | 1 | `ROM1[2]` | `Flags4.EN_ZN_N` | Active-low | `1` |
| `EN_C_N` | 1 | `ROM1[3]` | `Flags4.EN_C_N` | Active-low | `1` |
| `EN_V_N` | 1 | `ROM1[4]` | `Flags4.EN_V_N` | Active-low | `1` |
| `WB_SEL` | 1 | `ROM1[5]` | `Mux2x8` #1 `S` (`0`=`ALU_OUT`, `1`=`DATA_BUS`) | Select | `0` |
| `WE` | 1 | `ROM1[6]` | `RegFile8x8.WE` | Active-high | `0` |
| `RD_A_SEL` | 1 | `ROM1[7]` | `OPR8.RD_A_SEL` (`0`=`RD`, `1`=`RS`) | Select | `0` |
| `OP` | 4 | `ROM2[3:0]` | `ALU8.OP` | Binary | `0000` |
| `PC_INC` | 1 | `ROM2[4]` | `IntUnit.PC_INC_IN` (masked to `PC16.PC_INC`) | Active-high | `0` |
| `BRANCH_EN` | 1 | `ROM2[5]` | `BranchCond.BRANCH_EN` | Active-high | `0` |
| `STEP_RST` | 1 | `ROM2[6]` | `SC3.STEP_RST` | Active-high (sync) | `0` |
| `HALT` | 1 | `ROM2[7]` | `ClockReset.HALT` | Active-high | `0` |
| `IR_WE_N` | 1 | `ROM3[0]` | `IR8.IR_WE_N` | Active-low | `1` |
| `OPR_WE_N` | 1 | `ROM3[1]` | `OPR8.OPR_WE_N` | Active-low | `1` |
| `MAR_LO_WE_N` | 1 | `ROM3[2]` | `MAR16.MAR_LO_WE_N` | Active-low | `1` |
| `TMP_WE_N` | 1 | `ROM3[3]` | `TMP8.TMP_WE_N` | Active-low | `1` |
| `SP_LOAD_N` | 1 | `ROM3[4]` | `SP16.SP_LOAD_N` | Active-low (async) | `1` |
| `SP_UP` | 1 | `ROM3[5]` | `SP16.SP_UP` | Active-high | `0` |
| `SP_DOWN` | 1 | `ROM3[6]` | `SP16.SP_DOWN` | Active-high | `0` |
| `FLAGS_SRC` | 1 | `ROM3[7]` | `Flags4.FLAGS_SRC` (`0`=ALU, `1`=`BUS_IN`) | Select | `0` |
| `ALU_B_SEL` | 1 | `ROM4[0]` | `Mux2x8` #2 `S` (`0`=`BUS_B`, `1`=`TMP_OUT`) | Select | `0` |
| `EA_BASE_SEL` | 1 | `ROM4[1]` | `EA16.EA_BASE_SEL` (`0`=`SP`, `1`=`HL`) | Select | `0` |
| `EA_OFF_EN` | 1 | `ROM4[2]` | `EA16.EA_OFF_EN` | Active-high | `0` |
| `EA_OFF_SIGN` | 1 | `ROM4[3]` | `EA16.EA_OFF_SIGN` (`0`=unsigned, `1`=signed) | Select | `0` |
| `IE_SET` | 1 | `ROM4[4]` | `IntUnit.IE_SET` | Active-high | `0` |
| `IE_CLR` | 1 | `ROM4[5]` | `IntUnit.IE_CLR` | Active-high | `0` |
| `SPARE_0`, `SPARE_1` | 1 ea. | `ROM4[7:6]` | Unused | - | `0` |

### `ROM0` Bus-Driver Decode (`2x 74138`)

| Code | `ADDR_SRC` (`ROM0[2:0]`, `74138` #1) | `DATA_SRC` (`ROM0[5:3]`, `74138` #2) |
|---:|---|---|
| `0` | None (idle) | None (idle) |
| `1` | `PC_OE_N` (`Buf16` #1) | `MEM_OE_N` (`Mem64K` / `ConsoleIO`) |
| `2` | `MAR_OE_N` (`Buf16` #2) | `ALU_OE_N` (`Buf8` #1) |
| `3` | `SP_OE_N` (`Buf16` #3) | `PC_LO_OE_N` (`Buf8` #2) |
| `4` | `EA_OE_N` (`Buf16` #4) | `PC_HI_OE_N` (`Buf8` #3) |
| `5` | `VEC_OE_N` (`Buf16` #5) | `EA_LO_OE_N` (`Buf8` #4) |
| `6` | Spare (open) | `EA_HI_OE_N` (`Buf8` #5) |
| `7` | Spare (open) | `FLAGS_OE_N` (`Buf8` #6) |

Idle bytes: `ROM0 = 0x40`, `ROM1 = 0x1F`, `ROM2 = 0x00`, `ROM3 = 0x1F`, `ROM4 = 0x00`. `W_ADDR`, `RD_A`, and `RD_B` come straight from `OPR8`, so the microcode ROM does not store register numbers.

## 4. Encoding Decisions and Register ABI

- Endianness: little-endian (low byte first, high byte second) for all 16-bit values and addresses.
- Instruction length: 1, 2, 3, or 4 bytes (`IR8` opcode + optional `OPR8` byte + optional `imm8` or `addr16`).
- Control unit: microcode ROMs addressed by `{IR_OUT[7:0], STEP[2:0]}`.
- I/O: memory-mapped in `0xFE00-0xFFFF`, accessed with regular `LD` and `ST`.

Hardware treats `R0-R7` identically. Software uses this register convention for C code and OS calls:

| Register | Width | Role | Saved By | Notes |
|---|---:|---|---|---|
| `R0` | 8 | Return value (low byte if 16-bit) / arg 0 | Caller | Main accumulator |
| `R1` | 8 | 16-bit return high byte / arg 1 | Caller | Pairs with `R0` as `R0:R1` |
| `R2` | 8 | Scratch / arg 2 | Caller | Temp |
| `R3` | 8 | Scratch / arg 3 | Caller | Temp |
| `R4` | 8 | Local variable | Callee | Preserved across `CALL`/`RET` |
| `R5` | 8 | Local variable | Callee | Preserved across `CALL`/`RET` |
| `R6` | 8 | Local / default pointer low byte (`HL_LO`) | Callee | Pointer low byte (`R6:R7`) |
| `R7` | 8 | Local / default pointer high byte (`HL_HI`) | Callee | Pointer high byte (`R6:R7`) |

## 5. Opcode Map (`0x00-0xFF`)

| Range | Top Bits | Group | Notes |
|---|---|---|---|
| `0x00-0x03`, `0x06-0x07` | `00000xxx` | Control and Flags | `NOP` (`0x00`), `HLT` (`0x01`), `CLI` (`0x02`), `SEI` (`0x03`), `PUSHF` (`0x06`), `POPF` (`0x07`) |
| `0x10-0x13` | `000100xx` | Data Movement | `MOV`, `LDI`, `LD`, `ST` |
| `0x20-0x2F` | `0010xxxx` | ALU, Logic, Shifts, Compare | `0x20-0x2E` map `IR[3:0]` directly to `ALU8.OP`, `0x2F` is `CMP` |
| `0x30-0x3E` | `0011xxxx` | Jumps and Branches | `IR[3:0]` maps directly to `BranchCond.COND[3:0]` |
| `0x40-0x47` | `01000xxx` | Stack and Subroutines | `CALL`, `PUSH`, `POP`, `LDSP`, `LDSP_HL`, `ADDSP`, `RDSPL`, `RDSPH` |
| `0x50-0x55` | `01010xxx` | Indirect, Indexed, Stack-Relative | `LDP`, `STP`, `LDS`, `STS`, `LDX`, `STX` |
| `0x60-0x65` | `01100xxx` | Immediate ALU | `ADDI`, `SUBI`, `ANDI`, `ORI`, `XORI`, `CMPI` |
| `0x70` | `01110000` | Return | `RET` (`0x70`, ends in `0` for `BranchCond` Always) |
| `0x80` | `10000000` | Indirect Jump | `JMP_HL` (`0x80`, ends in `0` for `BranchCond` Always) |
| `0x90` | `10010000` | Software Interrupt | `SWI` (`0x90`, jumps to `0x0008`, ends in `0`) |
| `0xA0` | `10100000` | Interrupt Return | `IRET` (`0xA0`, ends in `0`) |
| `0xF0` | `11110000` | Hardware IRQ Trap | Injected by `IntUnit` on `T0` (jumps to `0x0004`, ends in `0`) |
| All other opcodes | - | Unused | Decoded as `NOP` (`STEP_RST` on `T1`) |

## 6. `OPR8` Byte Layout

| Bits | Name | Width | Purpose |
|---|---|---:|---|
| `[7:5]` | `RD` | 3 | Destination (`W_ADDR`) and `RD_A` when `RD_A_SEL = 0` |
| `[4:2]` | `RS` | 3 | Source (`RD_B` for 2-reg ALU ops, or `RD_A` when `RD_A_SEL = 1`) |
| `[1:0]` | `MODE` | 2 | Unused (`00`) |

## 7. Instruction Table

### 7.1 Control

| Mnemonic | Hex | Bin | Bytes | Operands | `ALU8.OP` | Flags | Action |
|---|---|---|---:|---|---|---|---|
| `NOP` | `0x00` | `00000000` | 1 | none | - | keep | Do nothing (safe zero-filled ROM default) |
| `HLT` | `0x01` | `00000001` | 1 | none | - | keep | Set `HALT = 1` (stops `ClockReset.CLK_OUT`) |

### 7.2 Data Movement

| Mnemonic | Hex | Bin | Bytes | Operands | `ALU8.OP` | Flags | Action |
|---|---|---|---:|---|---|---|---|
| `MOV Rd, Rs` | `0x10` | `00010000` | 2 | `OPR8` | `0xF` | keep | `Rd = Rs` (`RD_A_SEL=1`, `PASS A`) |
| `LDI Rd, imm8` | `0x11` | `00010001` | 3 | `OPR8, imm8` | - | keep | `Rd = imm8` |
| `LD Rd, [addr16]` | `0x12` | `00010010` | 4 | `OPR8, lo, hi` | - | keep | `Rd = Mem[addr16]` (works for ROM, RAM, and MMIO) |
| `ST [addr16], Rs` | `0x13` | `00010011` | 4 | `OPR8, lo, hi` | `0xF` | keep | `Mem[addr16] = Rs` (works for RAM and MMIO) |

### 7.3 ALU, Logic, Shifts, Compare

| Mnemonic | Hex | Bin | Bytes | Operands | `ALU8.OP` | Flags | Action |
|---|---|---|---:|---|---|---|---|
| `ADD Rd, Rs` | `0x20` | `00100000` | 2 | `OPR8` | `0x0` | `Z N C V` | `Rd = Rd + Rs` |
| `SUB Rd, Rs` | `0x21` | `00100001` | 2 | `OPR8` | `0x1` | `Z N C V` | `Rd = Rd - Rs` |
| `AND Rd, Rs` | `0x22` | `00100010` | 2 | `OPR8` | `0x2` | `Z N` | `Rd = Rd & Rs` |
| `OR Rd, Rs` | `0x23` | `00100011` | 2 | `OPR8` | `0x3` | `Z N` | `Rd = Rd \| Rs` |
| `XOR Rd, Rs` | `0x24` | `00100100` | 2 | `OPR8` | `0x4` | `Z N` | `Rd = Rd ^ Rs` |
| `NOT Rd` | `0x25` | `00100101` | 2 | `OPR8` | `0x5` | `Z N` | `Rd = ~Rd` |
| `SHL Rd` | `0x26` | `00100110` | 2 | `OPR8` | `0x6` | `Z N C` | `Rd = Rd << 1` (logical) |
| `SHR Rd` | `0x27` | `00100111` | 2 | `OPR8` | `0x7` | `Z N C` | `Rd = Rd >> 1` (logical) |
| `ASR Rd` | `0x28` | `00101000` | 2 | `OPR8` | `0x8` | `Z N C` | `Rd = Rd >> 1` (arithmetic) |
| `RCL Rd` | `0x29` | `00101001` | 2 | `OPR8` | `0x9` | `Z N C` | Rotate left through `C_Q` |
| `RCR Rd` | `0x2A` | `00101010` | 2 | `OPR8` | `0xA` | `Z N C` | Rotate right through `C_Q` |
| `ADC Rd, Rs` | `0x2B` | `00101011` | 2 | `OPR8` | `0xB` | `Z N C V` | `Rd = Rd + Rs + C_Q` |
| `SBC Rd, Rs` | `0x2C` | `00101100` | 2 | `OPR8` | `0xC` | `Z N C V` | `Rd = Rd - Rs - ~C_Q` |
| `INC Rd` | `0x2D` | `00101101` | 2 | `OPR8` | `0xD` | `Z N V` | `Rd = Rd + 1` (keeps `C`) |
| `DEC Rd` | `0x2E` | `00101110` | 2 | `OPR8` | `0xE` | `Z N V` | `Rd = Rd - 1` (keeps `C`) |
| `CMP Rd, Rs` | `0x2F` | `00101111` | 2 | `OPR8` | `0x1` | `Z N C V` | `Rd - Rs`, flags only (`WE=0`) |

### 7.4 Jumps and Branches

All are 3 bytes (`[opcode, addr_lo, addr_hi]`), preserve all flags, and feed `IR_OUT[3:0]` straight into `BranchCond.COND[3:0]`.

| Mnemonic | Hex | Bin | Action |
|---|---|---|---|
| `JMP addr16` | `0x30` | `00110000` | Unconditional jump |
| `JZ` / `JE addr16` | `0x31` | `00110001` | Jump if `Z_Q == 1` |
| `JNZ` / `JNE addr16` | `0x32` | `00110010` | Jump if `Z_Q == 0` |
| `JC` / `JAE addr16` | `0x33` | `00110011` | Jump if `C_Q == 1` (unsigned `>=`) |
| `JNC` / `JB addr16` | `0x34` | `00110100` | Jump if `C_Q == 0` (unsigned `<`) |
| `JN addr16` | `0x35` | `00110101` | Jump if `N_Q == 1` |
| `JNN addr16` | `0x36` | `00110110` | Jump if `N_Q == 0` |
| `JV addr16` | `0x37` | `00110111` | Jump if `V_Q == 1` |
| `JNV addr16` | `0x38` | `00111000` | Jump if `V_Q == 0` |
| `JL addr16` | `0x39` | `00111001` | Jump if signed `<` |
| `JGE addr16` | `0x3A` | `00111010` | Jump if signed `>=` |
| `JLE addr16` | `0x3B` | `00111011` | Jump if signed `<=` |
| `JG addr16` | `0x3C` | `00111100` | Jump if signed `>` |
| `JBE addr16` | `0x3D` | `00111101` | Jump if unsigned `<=` |
| `JA addr16` | `0x3E` | `00111110` | Jump if unsigned `>` |

### 7.5 Stack and Subroutines

| Mnemonic | Hex | Bin | Bytes | Operands | Action |
|---|---|---|---:|---|---|
| `CALL addr16` | `0x40` | `01000000` | 3 | `lo, hi` | Push `PC_HI`, push `PC_LO`, jump to `addr16` (`T0-T7`) |
| `PUSH Rs` | `0x41` | `01000001` | 2 | `OPR8` | `SP--`, `Mem[SP] = Rs` (`T0-T3`) |
| `POP Rd` | `0x42` | `01000010` | 2 | `OPR8` | `Rd = Mem[SP]`, `SP++` (`T0-T3`) |
| `LDSP addr16` | `0x43` | `01000011` | 3 | `lo, hi` | `SP = addr16` (`T0-T3`) |
| `LDSP_HL` | `0x44` | `01000100` | 1 | none | `SP = R6:R7` via `MAR16` (`T0-T3`) |
| `ADDSP imm8` | `0x45` | `01000101` | 2 | `imm8` | `SP = SP + sext(imm8)` via `MAR16` (`T0-T4`) |
| `RDSPL Rd` | `0x46` | `01000110` | 2 | `OPR8` | `Rd = SP_LO` (`T0-T2`) |
| `RDSPH Rd` | `0x47` | `01000111` | 2 | `OPR8` | `Rd = SP_HI` (`T0-T2`) |
| `RET` | `0x70` | `01110000` | 1 | none | Pop `PC_LO`, pop `PC_HI` into `MAR16`, jump to `MAR16` (`T0-T5`) |

### 7.6 Indirect, Indexed, and Stack-Relative Addressing

| Mnemonic | Hex | Bin | Bytes | Operands | Action |
|---|---|---|---:|---|---|
| `LDP Rd, [R6:R7]` | `0x50` | `01010000` | 2 | `OPR8` | `Rd = Mem[R6:R7]` (`T0-T2`) |
| `STP [R6:R7], Rs` | `0x51` | `01010001` | 2 | `OPR8` | `Mem[R6:R7] = Rs` (`T0-T2`) |
| `LDS Rd, [SP+imm8]` | `0x52` | `01010010` | 3 | `OPR8, imm8` | `Rd = Mem[SP + zext(imm8)]` (`T0-T3`) |
| `STS [SP+imm8], Rs` | `0x53` | `01010011` | 3 | `OPR8, imm8` | `Mem[SP + zext(imm8)] = Rs` (`T0-T3`) |
| `LDX Rd, [R6:R7+imm8]` | `0x54` | `01010100` | 3 | `OPR8, imm8` | `Rd = Mem[R6:R7 + zext(imm8)]` (`T0-T3`) |
| `STX [R6:R7+imm8], Rs` | `0x55` | `01010101` | 3 | `OPR8, imm8` | `Mem[R6:R7 + zext(imm8)] = Rs` (`T0-T3`) |
| `JMP_HL` | `0x80` | `10000000` | 1 | none | `PC = R6:R7` (`T0-T1`) |

### 7.7 Immediate ALU

All are 3 bytes (`[opcode, OPR8(Rd, 0), imm8]`) and take 4 cycles (`T0-T3`).

| Mnemonic | Hex | Bin | `ALU8.OP` | Flags | Action |
|---|---|---|---|---|---|
| `ADDI Rd, imm8` | `0x60` | `01100000` | `0x0` | `Z N C V` | `Rd = Rd + imm8` |
| `SUBI Rd, imm8` | `0x61` | `01100001` | `0x1` | `Z N C V` | `Rd = Rd - imm8` |
| `ANDI Rd, imm8` | `0x62` | `01100010` | `0x2` | `Z N` | `Rd = Rd & imm8` |
| `ORI Rd, imm8` | `0x63` | `01100011` | `0x3` | `Z N` | `Rd = Rd \| imm8` |
| `XORI Rd, imm8` | `0x64` | `01100100` | `0x4` | `Z N` | `Rd = Rd ^ imm8` |
| `CMPI Rd, imm8` | `0x65` | `01100101` | `0x1` | `Z N C V` | `Rd - imm8`, flags only (`WE=0`) |

### 7.8 Interrupts and Flags

Flags byte layout pushed/popped on the stack: `{0000, V_Q, C_Q, N_Q, Z_Q}` (`bit 0 = Z`, `bit 1 = N`, `bit 2 = C`, `bit 3 = V`, `bits 7:4 = 0`). Fixed vectors: `0x0000` reset, `0x0004` hardware `IRQ`, `0x0008` software `SWI`.

| Mnemonic | Hex | Bin | Bytes | Operands | Flags | Action |
|---|---|---|---:|---|---|---|
| `CLI` | `0x02` | `00000010` | 1 | none | keep | `IE = 0` (`T0-T1`) |
| `SEI` | `0x03` | `00000011` | 1 | none | keep | `IE = 1` (`T0-T1`) |
| `PUSHF` | `0x06` | `00000110` | 1 | none | keep | `SP--`, `Mem[SP] = FLAGS` (`T0-T2`) |
| `POPF` | `0x07` | `00000111` | 1 | none | `Z N C V` | `FLAGS = Mem[SP]`, `SP++` (`T0-T2`) |
| `SWI` | `0x90` | `10010000` | 1 | none | keep | `IE = 0`, push `PC_HI`, `PC_LO`, `FLAGS`, jump to `0x0008` (`T0-T7`) |
| `IRET` | `0xA0` | `10100000` | 1 | none | `Z N C V` | Pop `FLAGS`, `PC_LO`, `PC_HI`, `IE = 1`, jump to `MAR` (`T0-T7`) |
| `IRQ` (hw) | `0xF0` | `11110000` | 0 | none | keep | Injected by `IntUnit` on `T0`, masks `PC_INC`, `IE = 0`, push `PC_HI`, `PC_LO`, `FLAGS`, jump to `0x0004` (`T0-T7`) |

## 8. Branch Condition Table (`BranchCond`)

| Code (bin) | Mnemonic | Expression | Meaning |
|---|---|---|---|
| `0000` | `JMP` (`CALL`, `RET`, `JMP_HL`, `SWI`, `IRET`, `IRQ`) | `1` | Always |
| `0001` | `JZ` / `JE` | `Z_Q == 1` | Equal / zero |
| `0010` | `JNZ` / `JNE` | `Z_Q == 0` | Not equal / non-zero |
| `0011` | `JC` / `JAE` | `C_Q == 1` | Carry set / unsigned `>=` |
| `0100` | `JNC` / `JB` | `C_Q == 0` | Carry clear / unsigned `<` |
| `0101` | `JN` | `N_Q == 1` | Negative |
| `0110` | `JNN` | `N_Q == 0` | Non-negative |
| `0111` | `JV` | `V_Q == 1` | Overflow |
| `1000` | `JNV` | `V_Q == 0` | No overflow |
| `1001` | `JL` | `N_Q ^ V_Q == 1` | Signed `<` |
| `1010` | `JGE` | `N_Q ^ V_Q == 0` | Signed `>=` |
| `1011` | `JLE` | `Z_Q \| (N_Q ^ V_Q) == 1` | Signed `<=` |
| `1100` | `JG` | `(~Z_Q) & ~(N_Q ^ V_Q) == 1` | Signed `>` |
| `1101` | `JBE` | `Z_Q \| (~C_Q) == 1` | Unsigned `<=` |
| `1110` | `JA` | `(~Z_Q) & C_Q == 1` | Unsigned `>` |
| `1111` | unused | `0` | Never branch |

## 9. Micro-Step Timing Table (`T0-T7`)

Only non-idle control signals are listed.

| Instruction | Step | Action | Active Signals | `STEP_RST` |
|---|---|---|---|---:|
| All | `T0` | `IR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `IR_WE_N=0`, `PC_INC=1` | `0` |
| `NOP` (`0x00`) | `T1` | End | none | `1` |
| `HLT` (`0x01`) | `T1` | Halt | `HALT=1` | `0` |
| `MOV` (`0x10`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `MOV` (`0x10`) | `T2` | `Rd = Rs` | `RD_A_SEL=1`, `OP=1111`, `WB_SEL=0`, `WE=1` | `1` |
| `LDI` (`0x11`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `LDI` (`0x11`) | `T2` | `Rd = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1`, `PC_INC=1` | `1` |
| `LD` (`0x12`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `LD` (`0x12`) | `T2` | `MAR_LO = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_LO_WE_N=0`, `PC_INC=1` | `0` |
| `LD` (`0x12`) | `T3` | `MAR_HI = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_HI_WE_N=0`, `PC_INC=1` | `0` |
| `LD` (`0x12`) | `T4` | `Rd = Mem[MAR]` | `MAR_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `ST` (`0x13`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `ST` (`0x13`) | `T2` | `MAR_LO = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_LO_WE_N=0`, `PC_INC=1` | `0` |
| `ST` (`0x13`) | `T3` | `MAR_HI = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_HI_WE_N=0`, `PC_INC=1` | `0` |
| `ST` (`0x13`) | `T4` | `Mem[MAR] = Rs` | `MAR_OE_N=0`, `RD_A_SEL=1`, `OP=1111`, `ALU_OE_N=0`, `MEM_WE_N=0` | `1` |
| `ADD/SUB/ADC/SBC` | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `ADD/SUB/ADC/SBC` | `T2` | `Rd = ALU, ZNCV` | `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `1` |
| `AND/OR/XOR/NOT` | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `AND/OR/XOR/NOT` | `T2` | `Rd = ALU, ZN` | `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0` | `1` |
| `SHL/SHR/ASR/RCL/RCR` | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `SHL/SHR/ASR/RCL/RCR` | `T2` | `Rd = ALU, ZNC` | `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0` | `1` |
| `INC/DEC` | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `INC/DEC` | `T2` | `Rd = ALU, ZNV` | `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_V_N=0` | `1` |
| `CMP` (`0x2F`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `CMP` (`0x2F`) | `T2` | `Rd - Rs, ZNCV` | `OP=0001`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `1` |
| `JMP/Jcc` (`0x30-0x3E`) | `T1` | `MAR_LO = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_LO_WE_N=0`, `PC_INC=1` | `0` |
| `JMP/Jcc` (`0x30-0x3E`) | `T2` | `MAR_HI = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `MAR_HI_WE_N=0`, `PC_INC=1` | `0` |
| `JMP/Jcc` (`0x30-0x3E`) | `T3` | `if (cond) PC = MAR` | `MAR_OE_N=0`, `BRANCH_EN=1` | `1` |
| `CALL` (`0x40`) | `T1-T2` | `MAR = addr16, PC+=2` | `MAR_LO_WE_N=0` (`T1`), `MAR_HI_WE_N=0` (`T2`), `PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1` | `0` |
| `CALL` (`0x40`) | `T3` | `SP--` | `SP_DOWN=1` | `0` |
| `CALL` (`0x40`) | `T4` | `Mem[SP] = PC_HI` | `SP_OE_N=0`, `PC_HI_OE_N=0`, `MEM_WE_N=0` | `0` |
| `CALL` (`0x40`) | `T5` | `SP--` | `SP_DOWN=1` | `0` |
| `CALL` (`0x40`) | `T6` | `Mem[SP] = PC_LO` | `SP_OE_N=0`, `PC_LO_OE_N=0`, `MEM_WE_N=0` | `0` |
| `CALL` (`0x40`) | `T7` | `PC = MAR` | `MAR_OE_N=0`, `BRANCH_EN=1` | `1` |
| `PUSH` (`0x41`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `PUSH` (`0x41`) | `T2` | `SP--` | `SP_DOWN=1` | `0` |
| `PUSH` (`0x41`) | `T3` | `Mem[SP] = Rs` | `SP_OE_N=0`, `RD_A_SEL=1`, `OP=1111`, `ALU_OE_N=0`, `MEM_WE_N=0` | `1` |
| `POP` (`0x42`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `POP` (`0x42`) | `T2` | `Rd = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1` | `0` |
| `POP` (`0x42`) | `T3` | `SP++` | `SP_UP=1` | `1` |
| `LDSP` (`0x43`) | `T1-T2` | `MAR = addr16, PC+=2` | `MAR_LO_WE_N=0` (`T1`), `MAR_HI_WE_N=0` (`T2`), `PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1` | `0` |
| `LDSP` (`0x43`) | `T3` | `SP = MAR` | `SP_LOAD_N=0` | `1` |
| `LDSP_HL` (`0x44`) | `T1-T2` | `MAR = HL` | `EA_BASE_SEL=1`, `EA_LO_OE_N=0`/`MAR_LO_WE_N=0` (`T1`), `EA_HI_OE_N=0`/`MAR_HI_WE_N=0` (`T2`) | `0` |
| `LDSP_HL` (`0x44`) | `T3` | `SP = MAR` | `SP_LOAD_N=0` | `1` |
| `ADDSP` (`0x45`) | `T1` | `TMP = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `TMP_WE_N=0`, `PC_INC=1` | `0` |
| `ADDSP` (`0x45`) | `T2-T3` | `MAR = SP + sext(TMP)` | `EA_OFF_EN=1`, `EA_OFF_SIGN=1`, `EA_LO_OE_N=0`/`MAR_LO_WE_N=0` (`T2`), `EA_HI_OE_N=0`/`MAR_HI_WE_N=0` (`T3`) | `0` |
| `ADDSP` (`0x45`) | `T4` | `SP = MAR` | `SP_LOAD_N=0` | `1` |
| `RDSPL` (`0x46`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `RDSPL` (`0x46`) | `T2` | `Rd = SP_LO` | `EA_LO_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `RDSPH` (`0x47`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `RDSPH` (`0x47`) | `T2` | `Rd = SP_HI` | `EA_HI_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `LDP` (`0x50`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `LDP` (`0x50`) | `T2` | `Rd = Mem[HL]` | `EA_BASE_SEL=1`, `EA_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `STP` (`0x51`) | `T1` | `OPR = [PC], PC++` | `PC_OE_N=0`, `MEM_OE_N=0`, `OPR_WE_N=0`, `PC_INC=1` | `0` |
| `STP` (`0x51`) | `T2` | `Mem[HL] = Rs` | `EA_BASE_SEL=1`, `EA_OE_N=0`, `RD_A_SEL=1`, `OP=1111`, `ALU_OE_N=0`, `MEM_WE_N=0` | `1` |
| `LDS` (`0x52`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `LDS` (`0x52`) | `T3` | `Rd = Mem[SP + TMP]` | `EA_OFF_EN=1`, `EA_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `STS` (`0x53`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `STS` (`0x53`) | `T3` | `Mem[SP + TMP] = Rs` | `EA_OFF_EN=1`, `EA_OE_N=0`, `RD_A_SEL=1`, `OP=1111`, `ALU_OE_N=0`, `MEM_WE_N=0` | `1` |
| `LDX` (`0x54`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `LDX` (`0x54`) | `T3` | `Rd = Mem[HL + TMP]` | `EA_BASE_SEL=1`, `EA_OFF_EN=1`, `EA_OE_N=0`, `MEM_OE_N=0`, `WB_SEL=1`, `WE=1` | `1` |
| `STX` (`0x55`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `STX` (`0x55`) | `T3` | `Mem[HL + TMP] = Rs` | `EA_BASE_SEL=1`, `EA_OFF_EN=1`, `EA_OE_N=0`, `RD_A_SEL=1`, `OP=1111`, `ALU_OE_N=0`, `MEM_WE_N=0` | `1` |
| `ADDI/SUBI` (`0x60,0x61`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `ADDI/SUBI` (`0x60,0x61`) | `T3` | `Rd = ALU(Rd, TMP), ZNCV` | `ALU_B_SEL=1`, `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `1` |
| `ANDI/ORI/XORI` (`0x62-0x64`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `ANDI/ORI/XORI` (`0x62-0x64`) | `T3` | `Rd = ALU(Rd, TMP), ZN` | `ALU_B_SEL=1`, `OP=IR[3:0]`, `WE=1`, `FLAG_WE_N=0`, `EN_ZN_N=0` | `1` |
| `CMPI` (`0x65`) | `T1-T2` | `OPR, TMP = [PC], PC+=2` | `T1`: `OPR_WE_N=0`, `T2`: `TMP_WE_N=0` (`PC_OE_N=0`, `MEM_OE_N=0`, `PC_INC=1`) | `0` |
| `CMPI` (`0x65`) | `T3` | `Rd - TMP, ZNCV` | `ALU_B_SEL=1`, `OP=0001`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `1` |
| `RET` (`0x70`) | `T1` | `MAR_LO = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `MAR_LO_WE_N=0` | `0` |
| `RET` (`0x70`) | `T2` | `SP++` | `SP_UP=1` | `0` |
| `RET` (`0x70`) | `T3` | `MAR_HI = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `MAR_HI_WE_N=0` | `0` |
| `RET` (`0x70`) | `T4` | `SP++` | `SP_UP=1` | `0` |
| `RET` (`0x70`) | `T5` | `PC = MAR` | `MAR_OE_N=0`, `BRANCH_EN=1` | `1` |
| `JMP_HL` (`0x80`) | `T1` | `PC = HL` | `EA_BASE_SEL=1`, `EA_OE_N=0`, `BRANCH_EN=1` | `1` |
| `CLI` (`0x02`) | `T1` | `IE = 0` | `IE_CLR=1` | `1` |
| `SEI` (`0x03`) | `T1` | `IE = 1` | `IE_SET=1` | `1` |
| `PUSHF` (`0x06`) | `T1` | `SP--` | `SP_DOWN=1` | `0` |
| `PUSHF` (`0x06`) | `T2` | `Mem[SP] = FLAGS` | `SP_OE_N=0`, `FLAGS_OE_N=0`, `MEM_WE_N=0` | `1` |
| `POPF` (`0x07`) | `T1` | `FLAGS = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `FLAGS_SRC=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `0` |
| `POPF` (`0x07`) | `T2` | `SP++` | `SP_UP=1` | `1` |
| `SWI` (`0x90`) | `T1` | `SP--, IE = 0` | `SP_DOWN=1`, `IE_CLR=1` | `0` |
| `SWI` (`0x90`) | `T2` | `Mem[SP] = PC_HI` | `SP_OE_N=0`, `PC_HI_OE_N=0`, `MEM_WE_N=0` | `0` |
| `SWI` (`0x90`) | `T3` | `SP--` | `SP_DOWN=1` | `0` |
| `SWI` (`0x90`) | `T4` | `Mem[SP] = PC_LO` | `SP_OE_N=0`, `PC_LO_OE_N=0`, `MEM_WE_N=0` | `0` |
| `SWI` (`0x90`) | `T5` | `SP--` | `SP_DOWN=1` | `0` |
| `SWI` (`0x90`) | `T6` | `Mem[SP] = FLAGS` | `SP_OE_N=0`, `FLAGS_OE_N=0`, `MEM_WE_N=0` | `0` |
| `SWI` (`0x90`) | `T7` | `PC = 0x0008` | `VEC_OE_N=0`, `VEC_SEL=1`, `BRANCH_EN=1` | `1` |
| `IRET` (`0xA0`) | `T1` | `FLAGS = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `FLAGS_SRC=1`, `FLAG_WE_N=0`, `EN_ZN_N=0`, `EN_C_N=0`, `EN_V_N=0` | `0` |
| `IRET` (`0xA0`) | `T2` | `SP++` | `SP_UP=1` | `0` |
| `IRET` (`0xA0`) | `T3` | `MAR_LO = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `MAR_LO_WE_N=0` | `0` |
| `IRET` (`0xA0`) | `T4` | `SP++` | `SP_UP=1` | `0` |
| `IRET` (`0xA0`) | `T5` | `MAR_HI = Mem[SP]` | `SP_OE_N=0`, `MEM_OE_N=0`, `MAR_HI_WE_N=0` | `0` |
| `IRET` (`0xA0`) | `T6` | `SP++, IE = 1` | `SP_UP=1`, `IE_SET=1` | `0` |
| `IRET` (`0xA0`) | `T7` | `PC = MAR` | `MAR_OE_N=0`, `BRANCH_EN=1` | `1` |
| `IRQ` (`0xF0`) | `T1-T6` | Same as `SWI` | Same as `SWI` (`PC_INC` was suppressed on `T0`) | `0` |
| `IRQ` (`0xF0`) | `T7` | `PC = 0x0004` | `VEC_OE_N=0`, `VEC_SEL=0`, `BRANCH_EN=1` | `1` |

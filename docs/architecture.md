# Zenith CPU Architecture

Zenith is an 8-bit Von Neumann TTL CPU built in Logisim-evolution 5.1.0 ([zenith.circ](../zenith.circ), 30 circuits). It has a 16-bit address bus (64 KB unified address space) and an 8-bit data bus. See [isa.md](isa.md) and [instructions.md](instructions.md) for the instruction set.

## 1. Overview

The top-level `main` circuit combines the CPU core, `SP16` stack/call path, `TMP8` and `EA16` addressing path, `IntUnit` interrupt controller, and MMIO console (32 subcircuit instances plus Logisim `TTY` and `Keyboard`).

- Control: `ClockReset`, `SC3` (`STEP[2:0]`), `BranchCond`, `ControlUnit` (5x `2048x8` microcode ROMs plus 2x `74138` bus-driver decoders, 41 output pins), and `IntUnit` (1-bit `IE` flip-flop, `IRQ_TAKE`, `PC_INC` masking, and `VEC_ADDR` generator).
- Buses: `ADDR[15:0]` is driven by `PC16`, `MAR16`, `SP16`, `EA16`, and `IntUnit.VEC_ADDR` through 5x `Buf16` into `Mem64K`, `IODecoder`, `ConsoleIO`, and `PC16.PC_IN`. `DATA_BUS[7:0]` is shared across `Mem64K`, `ConsoleIO`, `ALU8` (`Buf8` #1), `PC_LO`/`PC_HI` (`Buf8` #2/#3), `EA_LO`/`EA_HI` (`Buf8` #4/#5), `Flags4.FLAGS_OUT` (`Buf8` #6), `IR8` (via `Mux2x8` #3 selecting `0xF0` on `IRQ_TAKE` vs `DATA_BUS`), `OPR8`, `TMP8`, `MAR16`, `Flags4.BUS_IN`, and `Mux2x8` #1 (`WB_SEL`: `A = DATA_BUS`, `B = ALU_OUT`).
- Datapath: `OPR8` drives `W_ADDR`, `RD_A` (through its internal `74157` `RD_A_SEL` mux), and `RD_B` into `RegFile8x8` (with async active-low `RESET_N`). `RegFile8x8` outputs `BUS_A`, `BUS_B`, and `HL_OUT[15:0]` (`{R7, R6}`). `Mux2x8` #2 (`ALU_B_SEL`) selects `BUS_B` vs `TMP_OUT` onto `ALU_B` for `ALU8.B`. `EA16` computes `BASE + OFFSET` from `SP_OUT`, `HL_OUT`, and `TMP_OUT`.
- MMIO: `Mem64K.CS_IO_N` drives `IODecoder`, which outputs `DEV0_CS_N` to `ConsoleIO` for Logisim `TTY` and `Keyboard`.
- Front panel on `main`: `Clock`, `MANUAL_CLOCK`, `STEP_MODE`, `RESET` button, `IRQ` button, and 6 status LEDs (`Z`, `N`, `C`, `V`, `IE`, `HALT`).
- Toolchain: `tools/gen_microcode.py` writes `tools/microcode/ucode_rom0..4.hex`. `tools/asm.py` assembles `.asm` programs in `tools/programs/` into Logisim `v2.0 raw` hex images. `tools/emu.py` provides an instruction-accurate emulator with MMIO console, `IRQ`/`SWI`, tracing, and a debugger.

## 2. Naming Convention

| Category | Pattern | Examples in `zenith.circ` |
|---|---|---|
| Top-level entry | `main` | `main` |
| Fixed-width registers, counters, buffers | `<Mnemonic><Width>` | `PC16`, `MAR16`, `IR8`, `TMP8`, `EA16`, `SC3`, `Buf16`, `Buf8`, `Flags4`, `SP16` |
| Datapath and system blocks | `<PascalCase><Dimension>` | `ALU8`, `RegFile8x8`, `Mem64K` |
| Multiplexers | `Mux<Inputs>x<Width>` | `Mux2x8` (2-to-1, 8-bit), `Mux8x8` (8-to-1, 8-bit) |
| Internal child subcircuits | `<Parent>_<Role>` | `ALU8_Core`, `ALU8_Decoder`, `ALU8_Flags`, `RegFile8x8_Reg8`, `RegFile8x8_Decoder` |
| Memory IC wrappers | `<Type>_<Part>` | `EEPROM_28C256`, `SRAM_64K` |
| Control and I/O blocks | `<PascalCase>` | `ClockReset`, `IntUnit`, `IODecoder`, `ConsoleIO` |
| Pins and tunnels | `ALL_CAPS_SNAKE_CASE` | `CLOCK`, `RESET`, `RESET_N`, `DATA_IN`, `MAR_LO_WE_N` |
| Active-low control signals | `<NAME>_N` suffix | `OE_N`, `CE_N`, `WE_N`, `PC_LOAD_N`, `IR_WE_N`, `FLAG_WE_N`, `EN_ZN_N`, `EN_C_N`, `EN_V_N` |

## 3. 64 KB Memory Map and MMIO Layout

| Address Range | Size | Target | Decode Condition |
|---|---|---|---|
| `0x0000-0x3FFF` | 16 KB | `EEPROM_28C256` (32K x 8 ROM, `ADDR[14]` tied to `Ground`) | `A15 = 0` and `A14 = 0` (`CS_ROM_N = 0`) |
| `0x4000-0xFDFF` | 47.5 KB | `SRAM_64K` (64K x 8 RAM) | `ROM_SEL = 0` and `IO_SEL = 0` (`CS_RAM_N = 0`) |
| `0xFE00-0xFFFF` | 512 B | Memory-mapped I/O (`IODecoder` + `ConsoleIO`) | `A[15:9]` all `1` (`CS_IO_N = 0`) |

### `Mem64K` Decode Logic

- `ROM_SEL = NOR(A14, A15)` (`1` below `0x4000`).
- `CS_ROM_N = NOT(ROM_SEL)` (`0` below `0x4000`, drives `EEPROM_28C256.CE_N`).
- `CS_IO_N = NAND8(A9..A15, 1)` (`0` for `0xFE00-0xFFFF`).
- `IO_SEL = NOT(CS_IO_N)` (`1` for `0xFE00-0xFFFF`).
- `RAM_SEL = NOR(ROM_SEL, IO_SEL)` (`1` for `0x4000-0xFDFF`).
- `CS_RAM_N = NOT(RAM_SEL)` (`0` for `0x4000-0xFDFF`, drives `SRAM_64K.CE_N`).
- Inside `EEPROM_28C256`: output buffer is enabled by `NOR(OE_N, CE_N)`.
- Inside `SRAM_64K`: RAM OE is `NOR(OE_N, CE_N)` and RAM WE is `NOR(WE_N, CE_N)`.

### MMIO Slots and Console Registers (`0xFE00-0xFEFF`)

| Address / Range | Name | Access | Behavior |
|---|---|---|---|
| `0xFE00-0xFE1F` | `DEV0_CS_N` (Slot 0) | - | Console (`ConsoleIO`, `TTY`, and `Keyboard`) |
| `0xFE00` | `CON_TX_DATA` (`TTY_WE`) | Write | Sends `DATA_IN[6:0]` to `TTY` on rising `CLK` |
| `0xFE01` | `CON_STATUS` | Read | `{000000, TX_READY=1, RX_AVAIL=KBD_AVAIL}` |
| `0xFE02` | `CON_RX_DATA` (`KBD_POP`) | Read | `{0, KBD_DATA[6:0]}`. Sets `KBD_POP = 1` to pop the keyboard buffer on rising `CLK` |
| `0xFE03` | `CON_CTRL` (`TTY_CLR`) | Write | Clears `TTY` (also cleared when `RESET_N = 0`) |
| `0xFE20-0xFE3F` | `DEV1_CS_N` (Slot 1) | - | Expansion slot 1 (open on `IODecoder`) |
| `0xFE40-0xFE5F` | `DEV2_CS_N` (Slot 2) | - | Expansion slot 2 (open on `IODecoder`) |
| `0xFE60-0xFE7F` | `DEV3_CS_N` (Slot 3) | - | Expansion slot 3 (open on `IODecoder`) |
| `0xFE80-0xFEFF` | Slots 4-7 | - | Open on `IODecoder` `74138` |
| `0xFF00-0xFFFF` | Upper block (`A8 = 1`) | - | Unassigned |

## 4. Control Signal Polarities

| Subcircuit | Pin Label | Width | Dir | Polarity / Trigger | Notes |
|---|---|---:|---|---|---|
| `PC16` | `RESET_N` | 1 | In | Active-low | Drives `74161` `~CLR` |
| `PC16` | `PC_LOAD_N` | 1 | In | Active-low | Parallel load enable on `74161` |
| `PC16` | `PC_INC` | 1 | In | Active-high | Count enable (`ENP` and stage 0 `ENT`) |
| `PC16` | `CLOCK` | 1 | In | Rising-edge | Shared across 4x `74161` |
| `MAR16` | `RESET` | 1 | In | Active-high | Drives `74173` `CLR` |
| `MAR16` | `MAR_LO_WE_N` | 1 | In | Active-low | Load enable for `M0-M7` (2x `74173`) |
| `MAR16` | `MAR_HI_WE_N` | 1 | In | Active-low | Load enable for `M8-M15` (2x `74173`) |
| `MAR16` | `CLOCK` | 1 | In | Rising-edge | Shared across 4x `74173` |
| `IR8` | `RESET` | 1 | In | Active-high | Drives `74173` `CLR` |
| `IR8` | `IR_WE_N` | 1 | In | Active-low | Load enable on both `74173` |
| `IR8` | `CLOCK` | 1 | In | Rising-edge | Shared across 2x `74173` |
| `Flags4` | `RESET` | 1 | In | Active-high | Drives `74173` `CLR` |
| `Flags4` | `FLAG_WE_N` | 1 | In | Active-low | Master flag write enable |
| `Flags4` | `EN_ZN_N` | 1 | In | Active-low | Enable for `Z` and `N` (`74173` #1) |
| `Flags4` | `EN_C_N` | 1 | In | Active-low | Enable for `C` (`74173` #2) |
| `Flags4` | `EN_V_N` | 1 | In | Active-low | Enable for `V` (`74173` #3) |
| `Flags4` | `BUS_IN` | 8 | In | Data bus input | Low nibble `[3:0]` feeds `74157` for `POPF`/`IRET` (`{V, C, N, Z}`) |
| `Flags4` | `FLAGS_SRC` | 1 | In | `0`=ALU, `1`=`BUS_IN` | Selects `74157` source into the 3x `74173` flag latches |
| `Flags4` | `FLAGS_OUT` | 8 | Out | `{0000, V_Q, C_Q, N_Q, Z_Q}` | Driven onto `DATA_BUS` through `Buf8` #6 (`FLAGS_OE_N`) |
| `Flags4` | `CLOCK` | 1 | In | Rising-edge | Shared across 3x `74173` |
| `IntUnit` | `IRQ_IN` | 1 | In | Active-high | External hardware interrupt request |
| `IntUnit` | `STEP` | 3 | In | Binary (`000`-`111`) | Current step from `SC3` (`T0` = `000`) |
| `IntUnit` | `PC_INC_IN` | 1 | In | Active-high | Unmasked `PC_INC` from `ControlUnit` |
| `IntUnit` | `IE_SET` | 1 | In | Active-high (sync) | Sets `IE_Q` to `1` on rising `CLOCK` (`SEI`, `IRET`) |
| `IntUnit` | `IE_CLR` | 1 | In | Active-high (sync) | Clears `IE_Q` to `0` on rising `CLOCK` (`CLI`, `SWI`, `IRQ`) |
| `IntUnit` | `VEC_SEL` | 1 | In | `0`=`0x0004`, `1`=`0x0008` | Selects hardware `IRQ` or `SWI` vector address |
| `IntUnit` | `CLOCK` | 1 | In | Rising-edge | Drives `74173` `CLK` |
| `IntUnit` | `RESET` | 1 | In | Active-high (async) | Clears `IE_Q = 0` via `74173` `CLR` |
| `IntUnit` | `IRQ_TAKE` | 1 | Out | Active-high | `1` on `T0` when `IE_Q = 1` and `IRQ_IN = 1`. Injects `0xF0` into `IR8` |
| `IntUnit` | `PC_INC_OUT` | 1 | Out | Active-high | `PC_INC_IN & ~IRQ_TAKE`, drives `PC16.PC_INC` |
| `IntUnit` | `IE_Q` | 1 | Out | Active-high | Current interrupt enable state |
| `IntUnit` | `VEC_ADDR` | 16 | Out | Unsigned address | `0x0004` (`VEC_SEL = 0`) or `0x0008` (`VEC_SEL = 1`) |
| `RegFile8x8` | `RESET_N` | 1 | In | Active-low (async) | Goes to `74273` `~CLR` on all 8x `RegFile8x8_Reg8` |
| `RegFile8x8` | `WE` | 1 | In | Active-high | Inverted inside `RegFile8x8_Decoder` for `74138` `~G2A`/`~G2B` while driving `G1` |
| `RegFile8x8` | `CLOCK` | 1 | In | Rising-edge | Shared across 8x `RegFile8x8_Reg8` |
| `RegFile8x8_Reg8` | `REG_LOAD` | 1 | In | Active-high | Selects `DATA_IN` vs held `Q` via `Mux2x8` |
| `RegFile8x8_Reg8` | `RESET_N` | 1 | In | Active-low (async) | Drives `74273` `~CLR` |
| `Mux8x8` | `EN` | 1 | In | Active-high | Drives `74138` `G1` |
| `Mux8x8` | `EN_N` | 1 | In | Active-low | Drives `74138` `~G2B` (`~G2A` grounded) |
| `Mux2x8` | `S` | 1 | In | `1` = `A`, `0` = `B` | `S` and inverted `S_N` drive the two `74245` `~OE` pins |
| `Buf16` | `OE_N` | 1 | In | Active-low | Drives both `74245` `~OE` (`DIR` grounded) |
| `Buf8` | `OE_N` | 1 | In | Active-low | Drives `74245` `~OE` (`DIR` grounded) |
| `Mem64K` | `MEM_OE_N` | 1 | In | Active-low | Read enable for ROM and RAM |
| `Mem64K` | `MEM_WE_N` | 1 | In | Active-low | Write enable for RAM (`EEPROM_28C256.WE_N` tied high) |
| `Mem64K` | `CLOCK` | 1 | In | Rising-edge | Goes to `SRAM_64K.CLOCK` |
| `Mem64K` | `CS_IO_N` | 1 | Out | Active-low | `0` when `ADDR` is in `0xFE00-0xFFFF` (`7430`) |
| `IODecoder` | `CS_IO_N` | 1 | In | Active-low | Drives `74138` `~G2A` (`~G2B` driven by `A8`) |
| `IODecoder` | `DEV0_CS_N`-`DEV3_CS_N` | 1 ea. | Out | Active-low | 32-byte slot selects (`0xFE00-0xFE7F`) |
| `ConsoleIO` | `DEV0_CS_N`, `MEM_OE_N`, `MEM_WE_N`, `RESET_N` | 1 ea. | In | Active-low | Slot 0 select, read/write strobes, reset |
| `ConsoleIO` | `TTY_WE`, `TTY_CLR`, `KBD_POP` | 1 ea. | Out | Active-high | Strobes for Logisim `TTY` and `Keyboard` |
| `EEPROM_28C256` | `OE_N`, `CE_N` | 1 ea. | In | Active-low | Combined with `NOR(OE_N, CE_N)` for output buffer |
| `EEPROM_28C256` | `WE_N` | 1 | In | Unused | Present on interface, unconnected inside |
| `SRAM_64K` | `OE_N`, `CE_N`, `WE_N` | 1 ea. | In | Active-low | Combined with `NOR(OE_N, CE_N)` and `NOR(WE_N, CE_N)` |
| `SRAM_64K` | `CLOCK` | 1 | In | Rising-edge | Writes into built-in `5:RAM` |
| `SC3` | `RESET` | 1 | In | Active-high | Inverted via `7404` to `74161` async `~CLR` |
| `SC3` | `STEP_RST` | 1 | In | Active-high | Inverted via `7404` to `74161` sync `~LOAD` (`D0-D3` grounded) |
| `SC3` | `CLOCK` | 1 | In | Rising-edge | Drives `74161` `CLK` |
| `ClockReset` | `STEP_MODE` | 1 | In | Active-high | `0` = `CLK_AUTO`, `1` = `CLK_MANUAL` |
| `ClockReset` | `HALT` | 1 | In | Active-high | `1` forces `CLK_OUT = 0` |
| `ClockReset` | `RESET_IN` | 1 | In | Active-high | Forces `CLK_OUT = 0`, drives `RESET = 1` and `RESET_N = 0` |
| `OPR8` | `OPR_WE_N` | 1 | In | Active-low | Latches operand byte from `DATA_BUS[7:0]` on rising `CLOCK` |
| `OPR8` | `RD_A_SEL` | 1 | In | `0` = `RD`, `1` = `RS` | Selects `RD_A` source in `74157` |
| `BranchCond` | `BRANCH_EN` | 1 | In | Active-high | Pulls `PC_LOAD_N = 0` when `COND[3:0]` matches `Flags4` |
| `ControlUnit` | `PC_OE_N`, `MAR_OE_N`, `SP_OE_N`, `EA_OE_N`, `VEC_OE_N` | 1 ea. | Out | Active-low | Decoded from `ROM0[2:0]` (`ADDR_SRC`) by `74138` #1 (`000` = none) |
| `ControlUnit` | `MEM_OE_N`, `ALU_OE_N`, `PC_LO_OE_N`, `PC_HI_OE_N`, `EA_LO_OE_N`, `EA_HI_OE_N`, `FLAGS_OE_N` | 1 ea. | Out | Active-low | Decoded from `ROM0[5:3]` (`DATA_SRC`) by `74138` #2 (`000` = none) |
| `ControlUnit` | `MEM_WE_N` | 1 | Out | Active-low | `ROM0[6]`, write enable for `Mem64K` and `ConsoleIO` |
| `ControlUnit` | `VEC_SEL` | 1 | Out | `0`=`0x0004`, `1`=`0x0008` | `ROM0[7]`, drives `IntUnit.VEC_SEL` |
| `ControlUnit` | `MAR_HI_WE_N` | 1 | Out | Active-low | `ROM1[0]`, drives `MAR16.MAR_HI_WE_N` |
| `ControlUnit` | `FLAG_WE_N` | 1 | Out | Active-low | `ROM1[1]`, drives `Flags4.FLAG_WE_N` |
| `ControlUnit` | `EN_ZN_N` | 1 | Out | Active-low | `ROM1[2]`, drives `Flags4.EN_ZN_N` |
| `ControlUnit` | `EN_C_N` | 1 | Out | Active-low | `ROM1[3]`, drives `Flags4.EN_C_N` |
| `ControlUnit` | `EN_V_N` | 1 | Out | Active-low | `ROM1[4]`, drives `Flags4.EN_V_N` |
| `ControlUnit` | `WB_SEL` | 1 | Out | `0`=`ALU_OUT`, `1`=`DATA_BUS` | `ROM1[5]`, drives `Mux2x8` #1 `S` |
| `ControlUnit` | `WE` | 1 | Out | Active-high | `ROM1[6]`, drives `RegFile8x8.WE` |
| `ControlUnit` | `RD_A_SEL` | 1 | Out | `0`=`RD`, `1`=`RS` | `ROM1[7]`, drives `OPR8.RD_A_SEL` |
| `ControlUnit` | `ALU_OP` | 4 | Out | Binary | `ROM2[3:0]`, drives `ALU8.OP` |
| `ControlUnit` | `PC_INC` | 1 | Out | Active-high | `ROM2[4]`, drives `IntUnit.PC_INC_IN` |
| `ControlUnit` | `BRANCH_EN` | 1 | Out | Active-high | `ROM2[5]`, drives `BranchCond.BRANCH_EN` |
| `ControlUnit` | `STEP_RST` | 1 | Out | Active-high (sync) | `ROM2[6]`, drives `SC3.STEP_RST` |
| `ControlUnit` | `HALT` | 1 | Out | Active-high | `ROM2[7]`, drives `ClockReset.HALT` |
| `ControlUnit` | `IR_WE_N` | 1 | Out | Active-low | `ROM3[0]`, drives `IR8.IR_WE_N` |
| `ControlUnit` | `OPR_WE_N` | 1 | Out | Active-low | `ROM3[1]`, drives `OPR8.OPR_WE_N` |
| `ControlUnit` | `MAR_LO_WE_N` | 1 | Out | Active-low | `ROM3[2]`, drives `MAR16.MAR_LO_WE_N` |
| `ControlUnit` | `TMP_WE_N` | 1 | Out | Active-low | `ROM3[3]`, drives `TMP8.TMP_WE_N` |
| `ControlUnit` | `SP_LOAD_N` | 1 | Out | Active-low (async) | `ROM3[4]`, drives `SP16.SP_LOAD_N` |
| `ControlUnit` | `SP_UP` | 1 | Out | Active-high | `ROM3[5]`, drives `SP16.SP_UP` |
| `ControlUnit` | `SP_DOWN` | 1 | Out | Active-high | `ROM3[6]`, drives `SP16.SP_DOWN` |
| `ControlUnit` | `FLAGS_SRC` | 1 | Out | `0`=ALU, `1`=`BUS_IN` | `ROM3[7]`, drives `Flags4.FLAGS_SRC` |
| `ControlUnit` | `ALU_B_SEL` | 1 | Out | `0`=`BUS_B`, `1`=`TMP_OUT` | `ROM4[0]`, drives `Mux2x8` #2 `S` (`ALU_B`) |
| `ControlUnit` | `EA_BASE_SEL` | 1 | Out | `0`=`SP_OUT`, `1`=`HL_OUT` | `ROM4[1]`, drives `EA16.EA_BASE_SEL` |
| `ControlUnit` | `EA_OFF_EN` | 1 | Out | Active-high | `ROM4[2]`, drives `EA16.EA_OFF_EN` |
| `ControlUnit` | `EA_OFF_SIGN` | 1 | Out | `0`=unsigned, `1`=signed | `ROM4[3]`, drives `EA16.EA_OFF_SIGN` |
| `ControlUnit` | `IE_SET` | 1 | Out | Active-high | `ROM4[4]`, drives `IntUnit.IE_SET` |
| `ControlUnit` | `IE_CLR` | 1 | Out | Active-high | `ROM4[5]`, drives `IntUnit.IE_CLR` |
| `TMP8` | `TMP_WE_N` | 1 | In | Active-low | Load enable on both `74173` |
| `TMP8` | `CLOCK` | 1 | In | Rising-edge | Shared across 2x `74173` |
| `TMP8` | `RESET` | 1 | In | Active-high (async) | Drives `74173` `CLR` |
| `EA16` | `EA_BASE_SEL` | 1 | In | `0`=`SP_IN`, `1`=`HL_IN` | Selects 16-bit base in 4x `74157` |
| `EA16` | `EA_OFF_EN` | 1 | In | Active-high | Gates `OFF_IN[7:0]` in 2x `7408` |
| `EA16` | `EA_OFF_SIGN` | 1 | In | `0`=unsigned, `1`=signed | Enables sign extension (`OFF7 & EA_OFF_SIGN`) |
| `SP16` | `SP_LOAD_N` | 1 | In | Active-low (async) | Drives `74193` `~LOAD` (`~PL`) |
| `SP16` | `SP_UP` | 1 | In | Active-high | Gated as `CLOCK \| ~SP_UP` into Chip 0 `UP` (`CPU`) |
| `SP16` | `SP_DOWN` | 1 | In | Active-high | Gated as `CLOCK \| ~SP_DOWN` into Chip 0 `DOWN` (`CPD`) |
| `SP16` | `RESET` | 1 | In | Active-high (async) | Drives `74193` `CLR` |

## 5. Subcircuit Reference (30 Circuits)

### 5.1 Top-Level and Main Blocks

| Circuit | Inputs | Outputs | Parts | Notes |
|---|---|---|---|---|
| `main` | `Clock` (`CLK_AUTO`), `MANUAL_CLOCK[1]`, `STEP_MODE[1]`, `RESET` (`Button`), `IRQ` (`Button`) | none | `ClockReset`, `SC3`, `BranchCond`, `ControlUnit`, `IntUnit`, `PC16`, `MAR16`, `SP16`, `IR8`, `OPR8`, `TMP8`, `EA16`, `Flags4`, `RegFile8x8`, `ALU8`, `Mem64K`, `IODecoder`, `ConsoleIO`, `TTY`, `Keyboard`, 5x `Buf16`, 6x `Buf8`, 3x `Mux2x8`, 6x `LED`, 2x `Button` (`RESET`, `IRQ`), `Probe`s | Top-level CPU, stack, effective-address unit, interrupt controller, and MMIO console. |
| `RegFile8x8` | `DATA_IN[8]`, `W_ADDR[3]`, `WE[1]`, `A_ADDR[3]`, `B_ADDR[3]`, `CLOCK[1]`, `RESET_N[1]` | `BUS_A[8]`, `BUS_B[8]`, `HL_OUT[16]` | 8x `RegFile8x8_Reg8` (`R0-R7`), 2x `Mux8x8`, `RegFile8x8_Decoder` | Dual read port plus `{R7, R6}` `HL_OUT` pointer output. `Mux8x8` stays enabled (`EN=Power`, `EN_N=Ground`). |
| `ALU8` | `A[8]`, `B[8]`, `OP[4]`, `CIN[1]` | `OUTPUT[8]`, `Z[1]`, `N[1]`, `C[1]`, `V[1]` | `ALU8_Core`, `ALU8_Decoder`, `ALU8_Flags`, 2x `Mux8x8`, 2x `7408`, 2x `7432`, 2x `7486`, 2x `7404` | 16-opcode ALU. `OP3` selects between the two `Mux8x8` blocks. |
| `Flags4` | `Z_IN[1]`, `N_IN[1]`, `C_IN[1]`, `V_IN[1]`, `FLAG_WE_N[1]`, `EN_ZN_N[1]`, `EN_C_N[1]`, `EN_V_N[1]`, `CLOCK[1]`, `RESET[1]`, `BUS_IN[8]`, `FLAGS_SRC[1]` | `Z_Q[1]`, `N_Q[1]`, `C_Q[1]`, `V_Q[1]`, `FLAGS_OUT[8]` | 3x `74173`, `74157` | Outputs always driven (`~M`/`~N` grounded). `74157` selects ALU flags vs `BUS_IN[3:0]`. `FLAGS_OUT` packs `{0000, V_Q, C_Q, N_Q, Z_Q}`. |
| `PC16` | `PC_IN[16]`, `PC_INC[1]`, `PC_LOAD_N[1]`, `CLOCK[1]`, `RESET_N[1]` | `PC_OUT[16]` | 4x `74161` | `PC_IN` comes from `ADDR[15:0]`. `PC_INC` is masked by `IntUnit.PC_INC_OUT`. Ripple-carry chain via `RCO0`/`RCO1`/`RCO2` into `ENT`. |
| `Buf16` | `D_IN[16]`, `OE_N[1]` | `D_OUT[16]` | 2x `74245` | 16-bit tri-state buffer (`DIR` grounded). |
| `Buf8` | `D_IN[8]`, `OE_N[1]` | `D_OUT[8]` | 1x `74245` | 8-bit tri-state buffer (`DIR` grounded). |
| `Mem64K` | `ADDR[16]`, `DATA_IN[8]`, `MEM_OE_N[1]`, `MEM_WE_N[1]`, `CLOCK[1]` | `DATA_OUT[8]`, `CS_IO_N[1]` | `EEPROM_28C256`, `SRAM_64K`, `7436`, `7404`, `7430` | `EEPROM_28C256.ADDR[14]` grounded, `WE_N` tied high. `7430` decodes `CS_IO_N` and excludes MMIO from RAM. |
| `IODecoder` | `ADDR[16]`, `CS_IO_N[1]` | `DEV0_CS_N[1]`-`DEV3_CS_N[1]` | 1x `74138` | Decodes `0xFE00-0xFEFF` into 8x 32-byte slots. `DEV0_CS_N` drives `ConsoleIO`, `DEV1-DEV3` are expansion outputs. |
| `ConsoleIO` | `ADDR[16]`, `DATA_IN[8]`, `DEV0_CS_N[1]`, `MEM_OE_N[1]`, `MEM_WE_N[1]`, `RESET_N[1]`, `KBD_AVAIL[1]`, `KBD_DATA[7]` | `DATA_OUT[8]`, `TTY_DATA[7]`, `TTY_WE[1]`, `TTY_CLR[1]`, `KBD_POP[1]` | `74138`, `7408`, `7404`, `Mux2x8`, `Buf8` | Slot 0 console adapter for Logisim `TTY` and `Keyboard` (`0xFE00-0xFE03`). |
| `EEPROM_28C256` | `ADDR[15]`, `OE_N[1]`, `CE_N[1]`, `WE_N[1]` | `D[8]` | `5:ROM` (32K x 8), `7402`, `Controlled Buffer` | `WE_N` is a placeholder pin (unconnected inside). |
| `SRAM_64K` | `ADDR[16]`, `D_IN[8]`, `OE_N[1]`, `CE_N[1]`, `WE_N[1]`, `CLOCK[1]` | `D_OUT[8]` | `5:RAM` (64K x 8, `asyncread=true`, `bibusControlled`), `7436` | Separate `D_IN`/`D_OUT`, rising-edge write. |
| `MAR16` | `DATA_IN[8]`, `MAR_LO_WE_N[1]`, `MAR_HI_WE_N[1]`, `CLOCK[1]`, `RESET[1]` | `MAR_OUT[16]` | 4x `74173` | Loads low byte (`M0-M7`) and high byte (`M8-M15`) separately from 8-bit `DATA_IN`. |
| `IR8` | `IR_WE_N[1]`, `CLOCK[1]`, `RESET[1]`, `DATA_IN[8]` | `IR_OUT[8]` | 2x `74173` | Outputs always driven (`~M`/`~N` grounded). |
| `TMP8` | `DATA_IN[8]`, `TMP_WE_N[1]`, `CLOCK[1]`, `RESET[1]` | `TMP_OUT[8]` | 2x `74173` | Shared 8-bit latch for immediate ALU and `EA16` offset. |
| `EA16` | `SP_IN[16]`, `HL_IN[16]`, `OFF_IN[8]`, `EA_BASE_SEL[1]`, `EA_OFF_EN[1]`, `EA_OFF_SIGN[1]` | `EA_OUT[16]` | 4x `74157`, 3x `7408`, 4x `74283` | Computes `SP` or `HL` plus optional zero- or sign-extended 8-bit offset. |
| `SC3` | `CLOCK[1]`, `RESET[1]`, `STEP_RST[1]` | `STEP[3]` | `74161`, `7404` | Always enabled (`ENP`/`ENT` tied to `Power`). Sync `STEP_RST` via `~LOAD` (`D0-D3` grounded), async `RESET` via `~CLR`. |
| `ClockReset` | `CLK_AUTO[1]`, `CLK_MANUAL[1]`, `STEP_MODE[1]`, `HALT[1]`, `RESET_IN[1]` | `CLK_OUT[1]`, `RESET[1]`, `RESET_N[1]` | `7404`, `7408`, `7432` | Clock mux, `HALT`/reset gating, and dual-polarity reset outputs. |
| `OPR8` | `DATA_IN[8]`, `OPR_WE_N[1]`, `RD_A_SEL[1]`, `CLOCK[1]`, `RESET[1]` | `W_ADDR[3]`, `RD_A[3]`, `RD_B[3]`, `MODE[2]`, `OPR_OUT[8]` | 2x `74173`, `74157` | Latches operand byte and selects `RD` vs `RS` for `RD_A`. |
| `BranchCond` | `Z_Q[1]`, `N_Q[1]`, `C_Q[1]`, `V_Q[1]`, `COND[4]`, `BRANCH_EN[1]` | `PC_LOAD_N[1]` | 2x `74151`, `7404`, `7486`, `7432`, `7408` | Evaluates branch conditions `0x0-0xE` gated by `BRANCH_EN`. |
| `ControlUnit` | `IR_OUT[8]`, `STEP[3]` | 41 control pins (`ROM0`-`ROM4` + `2x 74138`) | 5x `5:ROM` (`addrWidth=11`, `dataWidth=8`), 2x `74138` | Addressed by `{IR_OUT[7:0], STEP[2:0]}`. `74138` decoders encode `ADDR` and `DATA_BUS` drivers. |
| `IntUnit` | `IRQ_IN[1]`, `STEP[3]`, `PC_INC_IN[1]`, `IE_SET[1]`, `IE_CLR[1]`, `VEC_SEL[1]`, `CLOCK[1]`, `RESET[1]` | `IRQ_TAKE[1]`, `PC_INC_OUT[1]`, `IE_Q[1]`, `VEC_ADDR[16]` | `74173`, `7432`, `7404`, `7408` | 1-bit `IE` flag, `T0` interrupt detection, `PC_INC` suppression, and `0x0004`/`0x0008` vector generator. |
| `SP16` | `SP_IN[16]`, `SP_LOAD_N[1]`, `SP_UP[1]`, `SP_DOWN[1]`, `CLOCK[1]`, `RESET[1]` | `SP_OUT[16]` | 4x `74193`, `7404`, `7432` | Full-descending stack pointer with `~CO`/`~BO` ripple cascade and `CLOCK \| ~EN` gating. |

### 5.2 Internal Building Blocks

| Circuit | Inputs | Outputs | Parts | Notes |
|---|---|---|---|---|
| `RegFile8x8_Reg8` | `DATA_IN[8]`, `REG_LOAD[1]`, `CLOCK[1]`, `RESET_N[1]` | `DATA_OUT[8]` | `74273`, `Mux2x8` | Holds `Q` via `Mux2x8` when `REG_LOAD = 0`. `74273` drives `DATA_OUT` directly. |
| `RegFile8x8_Decoder` | `WE[1]`, `W_ADDR[3]` | `R0[1]`-`R7[1]` | `74138`, 2x `7404` | Active-high 3-to-8 write decoder. |
| `Mux8x8` | `R0[8]`-`R7[8]`, `S[3]`, `EN[1]`, `EN_N[1]` | `OUTPUT[8]` | 8x `74245`, `74138` | 8-to-1 8-bit tri-state mux. Used in `RegFile8x8` (2x) and `ALU8` (2x). |
| `Mux2x8` | `S[1]`, `A[8]`, `B[8]` | `OUTPUT[8]` | 2x `74245`, `7404` | 2-to-1 8-bit tri-state mux (`S=1` selects `A`, `S=0` selects `B`). Used in `RegFile8x8_Reg8` and `main` (3x). |
| `ALU8_Core` | `A[8]`, `B[8]`, `ZERO_B[1]`, `INV_B[1]`, `CIN_EFF[1]` | `RES_ARITH[8]`, `C_ARITH[1]`, `B_EFF7[1]` | 2x `74283`, 2x `74157`, 2x `7486` | 8-bit adder/subtractor core with B-zeroing muxes and conditional inversion. |
| `ALU8_Decoder` | `CIN[1]`, `OP[4]` | `ZERO_B[1]`, `INV_B[1]`, `CIN_EFF[1]` | `7486`, `7408`, `7432`, `Constant` | Generates arithmetic control signals for `ALU8_Core`. |
| `ALU8_Flags` | `A7[1]`, `A0[1]`, `B_EFF7[1]`, `C_ARITH[1]`, `OP[4]`, `RESULT[8]` | `Z[1]`, `N[1]`, `C[1]`, `V[1]` | `7402`, `7486`, `7408`, 2x `74151`, `7432` | Combinational Z, N, C, V flag generator. |

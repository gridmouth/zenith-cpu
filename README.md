# Zenith CPU

An 8-bit Von Neumann TTL CPU built in Logisim-evolution 5.1.0 using 74-series logic ICs. The repository includes the circuit file, microcode generator, two-pass assembler, instruction-accurate Python emulator, and a bootable ROM monitor with a syscall interface.

## Project Goals

The goal was to design and simulate a C-compatible CPU without making the architecture too barebones, while keeping hardware minimal by using 74-series TTL ICs instead of going down to discrete transistors. The design includes only what is needed for real software: a 64 KB address space, a hardware stack pointer, indirect and indexed addressing for pointers and stack frames, interrupts, and memory-mapped console I/O.

## Demo

![Zenith CPU Monitor Demo](docs/demo.gif)

*Captured in Logisim-evolution running the ROM monitor self-test (`test`) at 2x speed.*

## Specifications

| Parameter | Value |
| --- | --- |
| Architecture | 8-bit Von Neumann, little-endian |
| Buses | 16-bit `ADDR[15:0]`, 8-bit `DATA_BUS[7:0]` |
| Registers | 8x 8-bit general-purpose (`R0`-`R7`), `R6:R7` pointer pair (`HL`) |
| Special Registers | `PC16`, `SP16` (full-descending), `MAR16`, `IR8`, `OPR8`, `TMP8`, `Flags4` (`Z`, `N`, `C`, `V`), `IE` |
| Memory Map | `0x0000-0x3FFF` ROM (16 KB), `0x4000-0xFDFF` RAM (47.5 KB), `0xFE00-0xFFFF` MMIO (512 B) |
| Control Unit | Microcoded: 5x `2048x8` ROMs + 2x `74138` bus-driver decoders, 41 control lines, 8-step `SC3` (`T0`-`T7`) |
| Addressing | Immediate, direct 16-bit, register indirect (`[R6:R7]`), indexed (`[R6:R7+imm8]`), stack-relative (`[SP+imm8]`) |
| Interrupts | Fixed vectors: `0x0000` reset, `0x0004` hardware `IRQ`, `0x0008` software `SWI`, with `CLI`, `SEI`, `PUSHF`, `POPF`, `IRET` |
| Console MMIO | `0xFE00` TX data, `0xFE01` status, `0xFE02` RX data, `0xFE03` clear control (Slot 0 via `IODecoder`) |
| Instruction Set | 58 instructions + hardware `IRQ` trap (`0xF0`) |
| Implementation | 30 Logisim subcircuits, 185 74-series TTL ICs, 6 ROMs, 1 RAM |

## Block Diagram

```mermaid
flowchart TD
    CR["ClockReset"] --> SC["SC3 (T0-T7)"]
    SC --> CU["ControlUnit (5x ROM + 2x 74138)"]
    IR["IR8 / OPR8 / TMP8"] --> CU

    AU["Address Units: PC16, MAR16, SP16, EA16, IntUnit"]
    DP["Datapath: RegFile8x8 (R0-R7, HL), ALU8, Flags4"]
    BC["BranchCond (15 Conditions)"]
    ADDR["ADDR[15:0] Bus (5x Buf16)"]
    DATA["DATA_BUS[7:0] (6x Buf8)"]
    MEM["Mem64K (16 KB ROM, 47.5 KB RAM)"]
    IO["IODecoder + ConsoleIO (TTY, Keyboard)"]

    AU <--> ADDR
    ADDR --> MEM
    ADDR --> IO
    MEM <--> DATA
    IO <--> DATA
    DATA <--> DP
    DATA <--> IR
    DATA <--> AU
    DP --> BC
    BC --> AU
    CU -.->|"41 Control Signals"| DP
    CU -.->|"41 Control Signals"| AU
```

## Repository Structure

```text
zenith.circ              Logisim-evolution 5.1.0 schematic (30 circuits)
docs/
  architecture.md        Hardware architecture, memory map, and subcircuit specs
  isa.md                 ISA encoding, control signals, and micro-step timing
  instructions.md        Instruction reference with examples
  demo.gif               Logisim simulation demo (2x speed)
tools/
  gen_microcode.py       Microcode ROM generator and contention validator
  asm.py                 Two-pass assembler (.equ, .org, .byte, .word, .asciiz, .include)
  emu.py                 Instruction-accurate Python emulator and debugger
  microcode/             Generated ucode_rom0.hex .. ucode_rom4.hex
  programs/
    defs.asm             Shared MMIO, RAM layout, and syscall definitions
    monitor.asm          Bootable ROM monitor and SWI syscall kernel
    monitor.hex          Assembled ROM monitor image (2815 bytes)
    lib/                 Reusable assembly runtime library
    tests/               Hardware, emulator, and library verification programs
```

## Quick Start

Python 3 (standard library only) is required for the scripts in `tools/`.

| Command | Purpose |
| --- | --- |
| `py tools/emu.py tools/programs/monitor.asm -i` | Run the bootable ROM monitor interactively (`Ctrl+P` IRQ pulse, `Ctrl+B` debugger, `Ctrl+Q` quit) |
| `py tools/emu.py tools/programs/tests/test_suite.asm -i` | Run the full test suite (`Ctrl+P` to pulse `IRQ` when prompted) |
| `py tools/emu.py tools/programs/tests/test_addressing.asm --regs --dump 0x4001:1` | Run a single test with final registers and RAM dump |
| `py tools/emu.py tools/programs/tests/test_interrupts.asm -d` | Step through a program in the interactive debugger |
| `py tools/asm.py tools/programs/monitor.asm -o tools/programs/monitor.hex` | Assemble a program to a Logisim `v2.0 raw` hex image |
| `py tools/gen_microcode.py` | Regenerate and validate the 5 microcode ROM images |

### Running in Logisim-evolution

1. Open `zenith.circ` in Logisim-evolution 5.1.0.
2. In `ControlUnit`, load `tools/microcode/ucode_rom0.hex` through `ucode_rom4.hex` into `ROM0` through `ROM4`.
3. In `EEPROM_28C256`, load `tools/programs/monitor.hex` (or any assembled `tools/programs/tests/test_*.hex`).
4. In `main`, pulse `RESET` and enable the clock. For `monitor.hex`, type `h` into the `Keyboard` component for the command list.

## Documentation

- [Architecture](docs/architecture.md)
- [ISA and Micro-Step Specification](docs/isa.md)
- [Instruction Reference](docs/instructions.md)

## License

Released under the MIT License.

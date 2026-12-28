import argparse
import sys
from collections import deque
from pathlib import Path

ROM_SIZE = 0x4000
RAM_BASE = 0x4000
RAM_END = 0xFDFF
RAM_SIZE = RAM_END - RAM_BASE + 1

CON_TX_DATA = 0xFE00
CON_STATUS = 0xFE01
CON_RX_DATA = 0xFE02
CON_CTRL = 0xFE03

IRQ_VECTOR = 0x0004
SWI_VECTOR = 0x0008

DISASM_TABLE = {
    0x00: ("NOP", "none"),
    0x01: ("HLT", "none"),
    0x02: ("CLI", "none"),
    0x03: ("SEI", "none"),
    0x06: ("PUSHF", "none"),
    0x07: ("POPF", "none"),
    0x10: ("MOV", "rr"),
    0x11: ("LDI", "ri"),
    0x12: ("LD", "rm"),
    0x13: ("ST", "mr"),
    0x20: ("ADD", "rr"),
    0x21: ("SUB", "rr"),
    0x22: ("AND", "rr"),
    0x23: ("OR", "rr"),
    0x24: ("XOR", "rr"),
    0x25: ("NOT", "r"),
    0x26: ("SHL", "r"),
    0x27: ("SHR", "r"),
    0x28: ("ASR", "r"),
    0x29: ("RCL", "r"),
    0x2A: ("RCR", "r"),
    0x2B: ("ADC", "rr"),
    0x2C: ("SBC", "rr"),
    0x2D: ("INC", "r"),
    0x2E: ("DEC", "r"),
    0x2F: ("CMP", "rr"),
    0x30: ("JMP", "m"),
    0x31: ("JZ", "m"),
    0x32: ("JNZ", "m"),
    0x33: ("JC", "m"),
    0x34: ("JNC", "m"),
    0x35: ("JN", "m"),
    0x36: ("JNN", "m"),
    0x37: ("JV", "m"),
    0x38: ("JNV", "m"),
    0x39: ("JL", "m"),
    0x3A: ("JGE", "m"),
    0x3B: ("JLE", "m"),
    0x3C: ("JG", "m"),
    0x3D: ("JBE", "m"),
    0x3E: ("JA", "m"),
    0x40: ("CALL", "m"),
    0x41: ("PUSH", "rs"),
    0x42: ("POP", "r"),
    0x43: ("LDSP", "m"),
    0x44: ("LDSP_HL", "none"),
    0x45: ("ADDSP", "i"),
    0x46: ("RDSPL", "r"),
    0x47: ("RDSPH", "r"),
    0x50: ("LDP", "r_hl"),
    0x51: ("STP", "hl_r"),
    0x52: ("LDS", "r_spi"),
    0x53: ("STS", "spi_r"),
    0x54: ("LDX", "r_hli"),
    0x55: ("STX", "hli_r"),
    0x60: ("ADDI", "ri"),
    0x61: ("SUBI", "ri"),
    0x62: ("ANDI", "ri"),
    0x63: ("ORI", "ri"),
    0x64: ("XORI", "ri"),
    0x65: ("CMPI", "ri"),
    0x70: ("RET", "none"),
    0x80: ("JMP_HL", "none"),
    0x90: ("SWI", "none"),
    0xA0: ("IRET", "none"),
}


def decode_escapes(text: str) -> str:
    escapes = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "0": "\0"}
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in escapes:
            out.append(escapes[text[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def load_v2_raw(path: Path) -> list[int]:
    data: list[int] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines:
        s = line.strip()
        if not s or s.lower() == "v2.0 raw":
            continue
        for tok in s.split():
            if "*" in tok:
                count_str, val_str = tok.split("*", 1)
                count = int(count_str, 10)
                val = int(val_str, 16) & 0xFF
                data.extend([val] * count)
            else:
                data.append(int(tok, 16) & 0xFF)
    return data


def load_image(path: Path) -> tuple[list[int], dict[str, int]]:
    if path.suffix.lower() == ".asm":
        tools_dir = str(Path(__file__).resolve().parent)
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        from asm import assemble

        source = path.read_text(encoding="utf-8")
        image, _listing, symbols = assemble(
            source,
            base_dir=path.resolve().parent,
            source_name=path.name,
        )
    else:
        image = load_v2_raw(path)
        symbols = {}

    if len(image) > ROM_SIZE:
        raise ValueError(f"Image too large for 16 KB ROM: {len(image)} bytes (max {ROM_SIZE})")
    return image, symbols


def signed8(val: int) -> int:
    val &= 0xFF
    return val - 0x100 if val & 0x80 else val


class ZenithCPU:
    def __init__(self, tx_callback=None, clear_callback=None):
        self.rom = bytearray(ROM_SIZE)
        self.ram = bytearray(RAM_SIZE)
        self.regs = [0] * 8
        self.pc = 0
        self.sp = 0
        self.z = 0
        self.n = 0
        self.c = 0
        self.v = 0
        self.ie = 0
        self.irq_pending = False
        self.irq_level = False
        self.halted = False
        self.cycles = 0
        self.instructions = 0
        self.rx_queue: deque[int] = deque()
        self.tx_buffer: list[str] = []
        self.tty_clears = 0
        self.tx_callback = tx_callback
        self.clear_callback = clear_callback

    def load_rom(self, data: list[int] | bytes):
        self.rom[:] = b"\x00" * ROM_SIZE
        self.rom[: len(data)] = bytes(data)

    def reset(self):
        self.regs = [0] * 8
        self.pc = 0
        self.sp = 0
        self.z = 0
        self.n = 0
        self.c = 0
        self.v = 0
        self.ie = 0
        self.irq_pending = False
        self.halted = False
        self.cycles = 0
        self.instructions = 0

    def queue_input(self, text: str):
        for ch in text:
            self.rx_queue.append(ord(ch) & 0x7F)

    def pulse_irq(self):
        self.irq_pending = True

    def flags_byte(self) -> int:
        return (self.v << 3) | (self.c << 2) | (self.n << 1) | self.z

    def set_flags_byte(self, val: int):
        self.z = (val >> 0) & 1
        self.n = (val >> 1) & 1
        self.c = (val >> 2) & 1
        self.v = (val >> 3) & 1

    def hl(self) -> int:
        return ((self.regs[7] & 0xFF) << 8) | (self.regs[6] & 0xFF)

    def read8(self, addr: int) -> int:
        addr &= 0xFFFF
        if addr < ROM_SIZE:
            return self.rom[addr]
        if RAM_BASE <= addr <= RAM_END:
            return self.ram[addr - RAM_BASE]
        if addr == CON_STATUS:
            return 0x02 | (0x01 if self.rx_queue else 0x00)
        if addr == CON_RX_DATA:
            if self.rx_queue:
                return self.rx_queue.popleft() & 0x7F
            return 0x00
        return 0x00

    def write8(self, addr: int, val: int):
        addr &= 0xFFFF
        val &= 0xFF
        if RAM_BASE <= addr <= RAM_END:
            self.ram[addr - RAM_BASE] = val
        elif addr == CON_TX_DATA:
            ch = chr(val & 0x7F)
            self.tx_buffer.append(ch)
            if self.tx_callback is not None:
                self.tx_callback(ch)
        elif addr == CON_CTRL:
            self.tty_clears += 1
            if self.clear_callback is not None:
                self.clear_callback()

    def push8(self, val: int):
        self.sp = (self.sp - 1) & 0xFFFF
        self.write8(self.sp, val & 0xFF)

    def pop8(self) -> int:
        val = self.read8(self.sp)
        self.sp = (self.sp + 1) & 0xFFFF
        return val

    def fetch8(self) -> int:
        val = self.read8(self.pc)
        self.pc = (self.pc + 1) & 0xFFFF
        return val

    def fetch16(self) -> int:
        lo = self.fetch8()
        hi = self.fetch8()
        return (hi << 8) | lo

    def alu(self, op: int, a: int, b: int, en_zn=False, en_c=False, en_v=False) -> int:
        a &= 0xFF
        b &= 0xFF
        c_out = 0
        v_out = 0

        if op == 0x0:
            total = a + b
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (b ^ res)) & 0x80) else 0
        elif op == 0x1:
            b_eff = (~b) & 0xFF
            total = a + b_eff + 1
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (b_eff ^ res)) & 0x80) else 0
        elif op == 0x2:
            res = a & b
        elif op == 0x3:
            res = a | b
        elif op == 0x4:
            res = a ^ b
        elif op == 0x5:
            res = (~a) & 0xFF
        elif op == 0x6:
            c_out = (a >> 7) & 1
            res = (a << 1) & 0xFF
        elif op == 0x7:
            c_out = a & 1
            res = (a >> 1) & 0x7F
        elif op == 0x8:
            c_out = a & 1
            res = ((a >> 1) | (a & 0x80)) & 0xFF
        elif op == 0x9:
            c_out = (a >> 7) & 1
            res = ((a << 1) | self.c) & 0xFF
        elif op == 0xA:
            c_out = a & 1
            res = ((a >> 1) | (self.c << 7)) & 0xFF
        elif op == 0xB:
            total = a + b + self.c
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (b ^ res)) & 0x80) else 0
        elif op == 0xC:
            b_eff = (~b) & 0xFF
            total = a + b_eff + self.c
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (b_eff ^ res)) & 0x80) else 0
        elif op == 0xD:
            total = a + 1
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (1 ^ res)) & 0x80) else 0
        elif op == 0xE:
            total = a + 0xFF
            res = total & 0xFF
            c_out = 1 if total > 0xFF else 0
            v_out = 1 if (((a ^ res) & (0xFF ^ res)) & 0x80) else 0
        elif op == 0xF:
            res = a
        else:
            raise AssertionError(f"Unknown ALU op 0x{op:X}")

        if en_zn:
            self.z = 1 if res == 0 else 0
            self.n = (res >> 7) & 1
        if en_c:
            self.c = c_out
        if en_v:
            self.v = v_out
        return res

    def cond_met(self, code: int) -> bool:
        z, n, c, v = self.z, self.n, self.c, self.v
        nv = n ^ v
        if code == 0x0:
            return True
        if code == 0x1:
            return z == 1
        if code == 0x2:
            return z == 0
        if code == 0x3:
            return c == 1
        if code == 0x4:
            return c == 0
        if code == 0x5:
            return n == 1
        if code == 0x6:
            return n == 0
        if code == 0x7:
            return v == 1
        if code == 0x8:
            return v == 0
        if code == 0x9:
            return nv == 1
        if code == 0xA:
            return nv == 0
        if code == 0xB:
            return z == 1 or nv == 1
        if code == 0xC:
            return z == 0 and nv == 0
        if code == 0xD:
            return z == 1 or c == 0
        if code == 0xE:
            return z == 0 and c == 1
        return False

    def step(self) -> str:
        if self.halted:
            return "HALT"

        if self.ie and (self.irq_level or self.irq_pending):
            self.irq_pending = False
            self.ie = 0
            ret_pc = self.pc
            self.push8((ret_pc >> 8) & 0xFF)
            self.push8(ret_pc & 0xFF)
            self.push8(self.flags_byte())
            self.pc = IRQ_VECTOR
            self.cycles += 8
            self.instructions += 1
            return f"IRQ -> 0x{IRQ_VECTOR:04X} (ret=0x{ret_pc:04X})"

        op = self.fetch8()
        self.instructions += 1

        if op == 0x00:
            self.cycles += 2
        elif op == 0x01:
            self.halted = True
            self.cycles += 2
        elif op == 0x02:
            self.ie = 0
            self.cycles += 2
        elif op == 0x03:
            self.ie = 1
            self.cycles += 2
        elif op == 0x06:
            self.push8(self.flags_byte())
            self.cycles += 3
        elif op == 0x07:
            self.set_flags_byte(self.pop8())
            self.cycles += 3
        elif op == 0x10:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            rs = (opr >> 2) & 7
            self.regs[rd] = self.regs[rs]
            self.cycles += 3
        elif op == 0x11:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = imm
            self.cycles += 3
        elif op == 0x12:
            opr = self.fetch8()
            addr = self.fetch16()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.read8(addr)
            self.cycles += 5
        elif op == 0x13:
            opr = self.fetch8()
            addr = self.fetch16()
            rs = (opr >> 2) & 7
            self.write8(addr, self.regs[rs])
            self.cycles += 5
        elif 0x20 <= op <= 0x2E:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            rs = (opr >> 2) & 7
            alu_op = op & 0x0F
            en_zn = True
            en_c = op in (0x20, 0x21, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2C)
            en_v = op in (0x20, 0x21, 0x2B, 0x2C, 0x2D, 0x2E)
            self.regs[rd] = self.alu(alu_op, self.regs[rd], self.regs[rs], en_zn, en_c, en_v)
            self.cycles += 3
        elif op == 0x2F:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            rs = (opr >> 2) & 7
            self.alu(0x1, self.regs[rd], self.regs[rs], True, True, True)
            self.cycles += 3
        elif 0x30 <= op <= 0x3E:
            target = self.fetch16()
            if self.cond_met(op & 0x0F):
                self.pc = target
            self.cycles += 4
        elif op == 0x40:
            target = self.fetch16()
            self.push8((self.pc >> 8) & 0xFF)
            self.push8(self.pc & 0xFF)
            self.pc = target
            self.cycles += 8
        elif op == 0x41:
            opr = self.fetch8()
            rs = (opr >> 2) & 7
            self.push8(self.regs[rs])
            self.cycles += 4
        elif op == 0x42:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.pop8()
            self.cycles += 4
        elif op == 0x43:
            self.sp = self.fetch16()
            self.cycles += 4
        elif op == 0x44:
            self.sp = self.hl()
            self.cycles += 4
        elif op == 0x45:
            off = signed8(self.fetch8())
            self.sp = (self.sp + off) & 0xFFFF
            self.cycles += 5
        elif op == 0x46:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.sp & 0xFF
            self.cycles += 3
        elif op == 0x47:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = (self.sp >> 8) & 0xFF
            self.cycles += 3
        elif op == 0x50:
            opr = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.read8(self.hl())
            self.cycles += 3
        elif op == 0x51:
            opr = self.fetch8()
            rs = (opr >> 2) & 7
            self.write8(self.hl(), self.regs[rs])
            self.cycles += 3
        elif op == 0x52:
            opr = self.fetch8()
            off = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.read8((self.sp + off) & 0xFFFF)
            self.cycles += 4
        elif op == 0x53:
            opr = self.fetch8()
            off = self.fetch8()
            rs = (opr >> 2) & 7
            self.write8((self.sp + off) & 0xFFFF, self.regs[rs])
            self.cycles += 4
        elif op == 0x54:
            opr = self.fetch8()
            off = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.read8((self.hl() + off) & 0xFFFF)
            self.cycles += 4
        elif op == 0x55:
            opr = self.fetch8()
            off = self.fetch8()
            rs = (opr >> 2) & 7
            self.write8((self.hl() + off) & 0xFFFF, self.regs[rs])
            self.cycles += 4
        elif op == 0x60:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.alu(0x0, self.regs[rd], imm, True, True, True)
            self.cycles += 4
        elif op == 0x61:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.alu(0x1, self.regs[rd], imm, True, True, True)
            self.cycles += 4
        elif op == 0x62:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.alu(0x2, self.regs[rd], imm, True, False, False)
            self.cycles += 4
        elif op == 0x63:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.alu(0x3, self.regs[rd], imm, True, False, False)
            self.cycles += 4
        elif op == 0x64:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.regs[rd] = self.alu(0x4, self.regs[rd], imm, True, False, False)
            self.cycles += 4
        elif op == 0x65:
            opr = self.fetch8()
            imm = self.fetch8()
            rd = (opr >> 5) & 7
            self.alu(0x1, self.regs[rd], imm, True, True, True)
            self.cycles += 4
        elif op == 0x70:
            lo = self.pop8()
            hi = self.pop8()
            self.pc = (hi << 8) | lo
            self.cycles += 6
        elif op == 0x80:
            self.pc = self.hl()
            self.cycles += 2
        elif op == 0x90:
            self.ie = 0
            self.push8((self.pc >> 8) & 0xFF)
            self.push8(self.pc & 0xFF)
            self.push8(self.flags_byte())
            self.pc = SWI_VECTOR
            self.cycles += 8
        elif op == 0xA0:
            self.set_flags_byte(self.pop8())
            lo = self.pop8()
            hi = self.pop8()
            self.ie = 1
            self.pc = (hi << 8) | lo
            self.cycles += 8
        else:
            self.cycles += 2

        return ""

    def disasm_at(self, addr: int) -> str:
        addr &= 0xFFFF
        op = self.read8(addr)
        if op not in DISASM_TABLE:
            return f"DB 0x{op:02X}"
        mnem, fmt = DISASM_TABLE[op]
        if fmt == "none":
            return mnem
        b1 = self.read8(addr + 1)
        if fmt == "i":
            return f"{mnem} 0x{b1:02X}"
        rd = (b1 >> 5) & 7
        rs = (b1 >> 2) & 7
        if fmt == "r":
            return f"{mnem} R{rd}"
        if fmt == "rs":
            return f"{mnem} R{rs}"
        if fmt == "rr":
            return f"{mnem} R{rd}, R{rs}"
        if fmt == "r_hl":
            return f"{mnem} R{rd}, [R6:R7]"
        if fmt == "hl_r":
            return f"{mnem} [R6:R7], R{rs}"
        b2 = self.read8(addr + 2)
        if fmt == "ri":
            return f"{mnem} R{rd}, 0x{b2:02X}"
        if fmt == "r_spi":
            return f"{mnem} R{rd}, [SP+0x{b2:02X}]"
        if fmt == "spi_r":
            return f"{mnem} [SP+0x{b2:02X}], R{rs}"
        if fmt == "r_hli":
            return f"{mnem} R{rd}, [R6:R7+0x{b2:02X}]"
        if fmt == "hli_r":
            return f"{mnem} [R6:R7+0x{b2:02X}], R{rs}"
        if fmt == "m":
            target = (b2 << 8) | b1
            return f"{mnem} 0x{target:04X}"
        b3 = self.read8(addr + 3)
        target = (b3 << 8) | b2
        if fmt == "rm":
            return f"{mnem} R{rd}, [0x{target:04X}]"
        if fmt == "mr":
            return f"{mnem} [0x{target:04X}], R{rs}"
        return f"{mnem}"

    def format_regs(self) -> str:
        r_str = " ".join(f"R{i}={self.regs[i]:02X}" for i in range(8))
        return (
            f"PC={self.pc:04X} SP={self.sp:04X} HL={self.hl():04X} "
            f"Z={self.z} N={self.n} C={self.c} V={self.v} IE={self.ie} "
            f"HALT={1 if self.halted else 0}\n"
            f"{r_str}\n"
            f"instructions={self.instructions} cycles={self.cycles}"
        )

    def format_dump(self, start: int, length: int) -> str:
        lines = []
        for off in range(0, length, 16):
            addr = (start + off) & 0xFFFF
            chunk = [self.read8((addr + i) & 0xFFFF) for i in range(min(16, length - off))]
            hex_part = " ".join(f"{b:02X}" for b in chunk)
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append(f"{addr:04X}: {hex_part:<47}  {ascii_part}")
        return "\n".join(lines)


def parse_dump_spec(spec: str) -> tuple[int, int]:
    if ":" not in spec:
        return int(spec, 0) & 0xFFFF, 16
    addr_str, len_str = spec.split(":", 1)
    return int(addr_str, 0) & 0xFFFF, int(len_str, 0)


def parse_addr_or_symbol(token: str, symbols: dict[str, int]) -> int:
    if token in symbols:
        return symbols[token] & 0xFFFF
    return int(token, 0) & 0xFFFF


def poll_key_nonblocking():
    if sys.platform == "win32":
        import msvcrt

        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                if msvcrt.kbhit():
                    msvcrt.getwch()
                return None
            return ch
        return None
    import select

    rlist, _, _ = select.select([sys.stdin], [], [], 0)
    if rlist:
        return sys.stdin.read(1)
    return None


def run_debugger(cpu: ZenithCPU, symbols: dict[str, int], max_steps: int, trace: bool):
    breakpoints: set[int] = set()
    print(
        f"Debugger ready at PC=0x{cpu.pc:04X}. "
        "Commands: s [n], c, r, m <addr> [len], b <addr|label>, bd <addr|label>, irq, key <text>, q"
    )
    while True:
        print(f"[{cpu.pc:04X}] {cpu.disasm_at(cpu.pc)}")
        try:
            line = input("zdb> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            line = "s"
        parts = line.split(None, 2)
        cmd = parts[0].lower()

        if cmd == "q":
            break
        elif cmd == "r":
            print(cpu.format_regs())
        elif cmd == "s":
            count = int(parts[1], 0) if len(parts) > 1 else 1
            for _ in range(count):
                if cpu.halted:
                    print("CPU halted.")
                    break
                if trace:
                    print(f"  {cpu.pc:04X}: {cpu.disasm_at(cpu.pc)}")
                evt = cpu.step()
                if evt:
                    print(f"  [{evt}]")
        elif cmd == "c":
            ran = 0
            while not cpu.halted:
                if max_steps and cpu.instructions >= max_steps:
                    print(f"Reached max steps ({max_steps}).")
                    break
                if ran > 0 and cpu.pc in breakpoints:
                    print(f"Breakpoint hit at 0x{cpu.pc:04X}.")
                    break
                if trace:
                    print(f"  {cpu.pc:04X}: {cpu.disasm_at(cpu.pc)}")
                evt = cpu.step()
                if evt:
                    print(f"  [{evt}]")
                ran += 1
            if cpu.halted:
                print("CPU halted.")
        elif cmd == "m":
            if len(parts) < 2:
                print("Usage: m <addr|label> [len]")
                continue
            addr = parse_addr_or_symbol(parts[1], symbols)
            length = int(parts[2], 0) if len(parts) > 2 else 32
            print(cpu.format_dump(addr, length))
        elif cmd == "b":
            if len(parts) < 2:
                print("Breakpoints:", ", ".join(f"0x{b:04X}" for b in sorted(breakpoints)) or "(none)")
                continue
            bp = parse_addr_or_symbol(parts[1], symbols)
            breakpoints.add(bp)
            print(f"Breakpoint set at 0x{bp:04X}.")
        elif cmd == "bd":
            if len(parts) < 2:
                breakpoints.clear()
                print("Cleared all breakpoints.")
            else:
                bp = parse_addr_or_symbol(parts[1], symbols)
                breakpoints.discard(bp)
                print(f"Removed breakpoint at 0x{bp:04X}.")
        elif cmd == "irq":
            cpu.pulse_irq()
            print("IRQ pulse queued.")
        elif cmd == "key":
            raw = line.split(None, 1)[1] if len(parts) > 1 else ""
            cpu.queue_input(decode_escapes(raw))
            print(f"Queued {len(cpu.rx_queue)} byte(s).")
        else:
            print(f"Unknown command: {cmd}")


def main():
    parser = argparse.ArgumentParser(description="Zenith CPU Emulator")
    parser.add_argument("program", type=Path, help="Program file (.hex or .asm)")
    parser.add_argument("-i", "--interactive", action="store_true", help="Interactive console mode")
    parser.add_argument("-d", "--debug", action="store_true", help="Start in interactive debugger")
    parser.add_argument("--input", type=str, default="", help="Pre-queued keyboard input string")
    parser.add_argument("--irq-on-output", type=str, default=None, help="Pulse IRQ once output contains SUBSTR")
    parser.add_argument("--irq-at", type=int, default=None, help="Pulse IRQ at instruction count N")
    parser.add_argument("--max-steps", type=int, default=1_000_000, help="Max instructions (0 = unlimited)")
    parser.add_argument("--trace", action="store_true", help="Print executed instructions")
    parser.add_argument("--regs", action="store_true", help="Print final register state")
    parser.add_argument("--dump", action="append", default=[], help="Dump memory range addr:len (repeatable)")
    args = parser.parse_args()

    image, symbols = load_image(args.program)

    def on_tx(ch: str):
        sys.stdout.write(ch)
        sys.stdout.flush()

    def on_clear():
        if args.interactive:
            sys.stdout.write("\x1b[2J\x1b[H")
            sys.stdout.flush()

    cpu = ZenithCPU(tx_callback=on_tx, clear_callback=on_clear)
    cpu.load_rom(image)
    if args.input:
        cpu.queue_input(decode_escapes(args.input))

    if args.debug:
        run_debugger(cpu, symbols, args.max_steps, args.trace)
    else:
        if args.interactive:
            print("[interactive: Ctrl+P = IRQ pulse, Ctrl+B = debugger, Ctrl+Q = quit]")
        irq_fired_output = False
        irq_fired_step = False
        old_termios = None
        if args.interactive and sys.platform != "win32":
            import termios
            import tty

            old_termios = termios.tcgetattr(sys.stdin.fileno())
            tty.setcbreak(sys.stdin.fileno())
        try:
            while not cpu.halted:
                if args.max_steps and cpu.instructions >= args.max_steps:
                    break
                if args.irq_at is not None and not irq_fired_step and cpu.instructions >= args.irq_at:
                    cpu.pulse_irq()
                    irq_fired_step = True
                if args.irq_on_output and not irq_fired_output:
                    if args.irq_on_output in "".join(cpu.tx_buffer):
                        cpu.pulse_irq()
                        irq_fired_output = True
                if args.interactive and (cpu.instructions & 0x3F) == 0:
                    ch = poll_key_nonblocking()
                    if ch is not None:
                        if ch == "\x11":
                            print("\n[quit]")
                            break
                        if ch == "\x10":
                            cpu.pulse_irq()
                        elif ch == "\x02":
                            print("\n[break]")
                            if old_termios is not None:
                                import termios

                                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_termios)
                                old_termios = None
                            run_debugger(cpu, symbols, args.max_steps, args.trace)
                            break
                        else:
                            cpu.queue_input(ch)
                if args.trace:
                    print(f"[{cpu.pc:04X}] {cpu.disasm_at(cpu.pc)}  | R0={cpu.regs[0]:02X} SP={cpu.sp:04X} ZNCV={cpu.z}{cpu.n}{cpu.c}{cpu.v} IE={cpu.ie}")
                evt = cpu.step()
                if evt and args.trace:
                    print(f"  [{evt}]")
        except KeyboardInterrupt:
            print("\n[interrupted]")
        finally:
            if old_termios is not None:
                import termios

                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_termios)

    if cpu.tx_buffer and not cpu.tx_buffer[-1].endswith("\n"):
        print()
    if args.regs:
        print(cpu.format_regs())
    for spec in args.dump:
        addr, length = parse_dump_spec(spec)
        print(cpu.format_dump(addr, length))


if __name__ == "__main__":
    main()

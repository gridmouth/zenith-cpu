import argparse
import re
import sys
from pathlib import Path

INSTRUCTIONS = {
    "NOP":     (0x00, "none"),
    "HLT":     (0x01, "none"),
    "CLI":     (0x02, "none"),
    "SEI":     (0x03, "none"),
    "PUSHF":   (0x06, "none"),
    "POPF":    (0x07, "none"),
    "MOV":     (0x10, "rr"),
    "LDI":     (0x11, "ri"),
    "LD":      (0x12, "rm"),
    "ST":      (0x13, "mr"),
    "ADD":     (0x20, "rr"),
    "SUB":     (0x21, "rr"),
    "AND":     (0x22, "rr"),
    "OR":      (0x23, "rr"),
    "XOR":     (0x24, "rr"),
    "NOT":     (0x25, "r"),
    "SHL":     (0x26, "r"),
    "SHR":     (0x27, "r"),
    "ASR":     (0x28, "r"),
    "RCL":     (0x29, "r"),
    "RCR":     (0x2A, "r"),
    "ADC":     (0x2B, "rr"),
    "SBC":     (0x2C, "rr"),
    "INC":     (0x2D, "r"),
    "DEC":     (0x2E, "r"),
    "CMP":     (0x2F, "rr"),
    "JMP":     (0x30, "m"),
    "JZ":      (0x31, "m"),
    "JE":      (0x31, "m"),
    "JNZ":     (0x32, "m"),
    "JNE":     (0x32, "m"),
    "JC":      (0x33, "m"),
    "JAE":     (0x33, "m"),
    "JNC":     (0x34, "m"),
    "JB":      (0x34, "m"),
    "JN":      (0x35, "m"),
    "JNN":     (0x36, "m"),
    "JV":      (0x37, "m"),
    "JNV":     (0x38, "m"),
    "JL":      (0x39, "m"),
    "JGE":     (0x3A, "m"),
    "JLE":     (0x3B, "m"),
    "JG":      (0x3C, "m"),
    "JBE":     (0x3D, "m"),
    "JA":      (0x3E, "m"),
    "CALL":    (0x40, "m"),
    "PUSH":    (0x41, "rs"),
    "POP":     (0x42, "r"),
    "LDSP":    (0x43, "m"),
    "LDSP_HL": (0x44, "none"),
    "ADDSP":   (0x45, "i"),
    "RDSPL":   (0x46, "r"),
    "RDSPH":   (0x47, "r"),
    "LDP":     (0x50, "r_hl"),
    "STP":     (0x51, "hl_r"),
    "LDS":     (0x52, "r_spi"),
    "STS":     (0x53, "spi_r"),
    "LDX":     (0x54, "r_hli"),
    "STX":     (0x55, "hli_r"),
    "ADDI":    (0x60, "ri"),
    "SUBI":    (0x61, "ri"),
    "ANDI":    (0x62, "ri"),
    "ORI":     (0x63, "ri"),
    "XORI":    (0x64, "ri"),
    "CMPI":    (0x65, "ri"),
    "RET":     (0x70, "none"),
    "JMP_HL":  (0x80, "none"),
    "SWI":     (0x90, "none"),
    "IRET":    (0xA0, "none"),
}

FORMAT_LEN = {
    "none": 1,
    "i": 2,
    "rr": 2,
    "r": 2,
    "rs": 2,
    "ri": 3,
    "rm": 4,
    "mr": 4,
    "m": 3,
    "r_hl": 2,
    "hl_r": 2,
    "r_spi": 3,
    "spi_r": 3,
    "r_hli": 3,
    "hli_r": 3,
}


def strip_comment(line: str) -> str:
    quote_char = None
    escape = False
    out = []
    i = 0
    while i < len(line):
        ch = line[i]
        if quote_char is not None:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote_char:
                quote_char = None
            i += 1
        else:
            if ch in ('"', "'"):
                quote_char = ch
                out.append(ch)
                i += 1
            elif ch == ";":
                break
            elif ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                break
            else:
                out.append(ch)
                i += 1
    return "".join(out).strip()


def split_args(arg_str: str) -> list[str]:
    if not arg_str:
        return []
    args = []
    cur = []
    quote_char = None
    escape = False
    for ch in arg_str:
        if quote_char is not None:
            cur.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote_char:
                quote_char = None
        else:
            if ch in ('"', "'"):
                quote_char = ch
                cur.append(ch)
            elif ch == ",":
                part = "".join(cur).strip()
                if part:
                    args.append(part)
                cur = []
            else:
                cur.append(ch)
    part = "".join(cur).strip()
    if part:
        args.append(part)
    return args


def parse_reg(token: str, lineno: int) -> int:
    t = token.strip().upper()
    m = re.fullmatch(r"R([0-7])", t)
    if not m:
        raise ValueError(f"Line {lineno}: invalid register '{token}' (expected R0..R7)")
    return int(m.group(1))


def parse_mem(token: str, lineno: int) -> str:
    t = token.strip()
    if t.startswith("[") and t.endswith("]"):
        return t[1:-1].strip()
    raise ValueError(f"Line {lineno}: expected bracketed address '[addr]', got '{token}'")


def parse_hl_operand(token: str, lineno: int):
    inner = parse_mem(token, lineno).replace(" ", "").upper()
    if inner not in ("R6:R7", "HL"):
        raise ValueError(f"Line {lineno}: expected '[R6:R7]' or '[HL]', got '{token}'")


def parse_indexed_operand(token: str, base_names: tuple[str, ...], lineno: int) -> str:
    inner = parse_mem(token, lineno).strip()
    compact = inner.replace(" ", "")
    for base in base_names:
        if compact.upper() == base:
            return "0"
        if compact.upper().startswith(base + "+"):
            return compact[len(base) + 1 :]
    expected = " or ".join(f"[{b}+imm8]" for b in base_names)
    raise ValueError(f"Line {lineno}: expected {expected}, got '{token}'")


def parse_string_literal(raw: str, lineno: int) -> list[int]:
    s = raw.strip()
    if len(s) < 2 or s[0] != '"' or s[-1] != '"':
        raise ValueError(f"Line {lineno}: expected quoted string literal, got '{raw}'")
    escapes = {"n": 0x0A, "r": 0x0D, "t": 0x09, "\\": 0x5C, '"': 0x22, "0": 0x00}
    out = []
    i = 1
    while i < len(s) - 1:
        ch = s[i]
        if ch == "\\":
            i += 1
            if i >= len(s) - 1:
                raise ValueError(f"Line {lineno}: dangling escape in string literal")
            esc = s[i]
            if esc not in escapes:
                raise ValueError(f"Line {lineno}: unsupported escape '\\{esc}'")
            out.append(escapes[esc])
        else:
            out.append(ord(ch) & 0x7F)
        i += 1
    out.append(0x00)
    return out


def parse_char_literal(raw: str, lineno: int) -> int:
    escapes = {"n": 0x0A, "r": 0x0D, "t": 0x09, "\\": 0x5C, "'": 0x27, '"': 0x22, "0": 0x00, "b": 0x08}
    body = raw[1:-1]
    if body.startswith("\\"):
        if len(body) != 2 or body[1] not in escapes:
            raise ValueError(f"Line {lineno}: invalid character escape '{raw}'")
        return escapes[body[1]]
    if len(body) != 1:
        raise ValueError(f"Line {lineno}: invalid character literal '{raw}'")
    return ord(body) & 0x7F


def parse_value(token: str, symbols: dict[str, int], lineno: int) -> int:
    t = token.strip()
    if t.startswith("#"):
        t = t[1:].strip()
    if t.startswith("<"):
        return parse_value(t[1:], symbols, lineno) & 0xFF
    if t.startswith(">"):
        return (parse_value(t[1:], symbols, lineno) >> 8) & 0xFF
    if len(t) >= 3 and t[0] == "'" and t[-1] == "'":
        return parse_char_literal(t, lineno)
    if t in symbols:
        return symbols[t]
    try:
        return int(t, 0)
    except ValueError:
        raise ValueError(f"Line {lineno}: unknown symbol or invalid number '{token}'")


def encode_opr8(rd: int, rs: int) -> int:
    return ((rd & 0x07) << 5) | ((rs & 0x07) << 2)


def preprocess_lines(
    source: str,
    base_dir: Path | None,
    source_name: str = "<input>",
    include_stack: tuple[Path, ...] = (),
) -> list[tuple[str, int, str]]:
    out: list[tuple[str, int, str]] = []
    for lineno, raw in enumerate(source.splitlines(), start=1):
        text = strip_comment(raw)
        if text.lower().startswith(".include"):
            rest = text[len(".include") :].strip()
            if len(rest) < 2 or rest[0] != '"' or rest[-1] != '"':
                raise ValueError(f"{source_name}:{lineno}: .include expects quoted filename")
            if base_dir is None:
                raise ValueError(f"{source_name}:{lineno}: .include requires a base directory")
            rel = rest[1:-1]
            inc_path = (base_dir / rel).resolve()
            if inc_path in include_stack:
                raise ValueError(f"{source_name}:{lineno}: circular include '{rel}'")
            if not inc_path.is_file():
                raise ValueError(f"{source_name}:{lineno}: included file not found '{rel}'")
            inc_source = inc_path.read_text(encoding="utf-8")
            out.extend(
                preprocess_lines(
                    inc_source,
                    inc_path.parent,
                    source_name=inc_path.name,
                    include_stack=include_stack + (inc_path,),
                )
            )
        else:
            out.append((source_name, lineno, raw))
    return out


def assemble(source: str, base_dir: Path | None = None, source_name: str = "<input>"):
    lines = preprocess_lines(source, base_dir, source_name=source_name)
    statements = []
    symbols: dict[str, int] = {}

    pc = 0
    for src_name, lineno, raw in lines:
        text = strip_comment(raw)
        if not text:
            continue

        while ":" in text:
            colon_idx = text.find(":")
            dquote_idx = text.find('"')
            squote_idx = text.find("'")
            bracket_idx = text.find("[")
            if (
                (dquote_idx != -1 and dquote_idx < colon_idx)
                or (squote_idx != -1 and squote_idx < colon_idx)
                or (bracket_idx != -1 and bracket_idx < colon_idx)
            ):
                break
            label, rest = text.split(":", 1)
            label = label.strip()
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", label):
                raise ValueError(f"{src_name}:{lineno}: invalid label '{label}'")
            if label in symbols:
                raise ValueError(f"{src_name}:{lineno}: duplicate label '{label}'")
            symbols[label] = pc
            text = rest.strip()
            if not text:
                break

        if not text:
            continue

        parts = text.split(None, 1)
        mnem = parts[0].upper()
        arg_str = parts[1].strip() if len(parts) > 1 else ""

        if mnem == ".EQU":
            if "," in arg_str:
                args = split_args(arg_str)
            else:
                args = arg_str.split(None, 1)
            if len(args) != 2:
                raise ValueError(f"{src_name}:{lineno}: .equ expects 'NAME, value' or 'NAME value'")
            sym_name, val_expr = args[0].strip(), args[1].strip()
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", sym_name):
                raise ValueError(f"{src_name}:{lineno}: invalid symbol name '{sym_name}'")
            if sym_name in symbols:
                raise ValueError(f"{src_name}:{lineno}: duplicate symbol '{sym_name}'")
            symbols[sym_name] = parse_value(val_expr, symbols, lineno)
        elif mnem == ".ORG":
            args = split_args(arg_str)
            if len(args) != 1:
                raise ValueError(f"{src_name}:{lineno}: .org expects 1 argument")
            pc = parse_value(args[0], symbols, lineno)
            if not (0 <= pc <= 0xFFFF):
                raise ValueError(f"{src_name}:{lineno}: .org address out of range: 0x{pc:X}")
            statements.append((lineno, pc, mnem, args, raw))
        elif mnem == ".BYTE":
            args = split_args(arg_str)
            if not args:
                raise ValueError(f"{src_name}:{lineno}: .byte expects at least 1 value")
            statements.append((lineno, pc, mnem, args, raw))
            pc += len(args)
        elif mnem == ".WORD":
            args = split_args(arg_str)
            if not args:
                raise ValueError(f"{src_name}:{lineno}: .word expects at least 1 value")
            statements.append((lineno, pc, mnem, args, raw))
            pc += 2 * len(args)
        elif mnem == ".ASCIIZ":
            bs = parse_string_literal(arg_str, lineno)
            statements.append((lineno, pc, mnem, [arg_str], raw))
            pc += len(bs)
        elif mnem in INSTRUCTIONS:
            args = split_args(arg_str)
            _op, fmt = INSTRUCTIONS[mnem]
            statements.append((lineno, pc, mnem, args, raw))
            pc += FORMAT_LEN[fmt]
        else:
            raise ValueError(f"{src_name}:{lineno}: unknown instruction '{mnem}'")

    memory: dict[int, int] = {}
    listing = []
    max_addr = -1

    for lineno, addr, mnem, args, raw in statements:
        if mnem == ".ORG":
            listing.append((addr, [], raw))
            continue

        if mnem == ".BYTE":
            bs = [parse_value(a, symbols, lineno) & 0xFF for a in args]
        elif mnem == ".WORD":
            bs = []
            for a in args:
                val = parse_value(a, symbols, lineno) & 0xFFFF
                bs.append(val & 0xFF)
                bs.append((val >> 8) & 0xFF)
        elif mnem == ".ASCIIZ":
            bs = parse_string_literal(args[0], lineno)
        else:
            op, fmt = INSTRUCTIONS[mnem]
            if fmt == "none":
                if len(args) != 0:
                    raise ValueError(f"Line {lineno}: {mnem} takes no operands")
                bs = [op]
            elif fmt == "i":
                if len(args) != 1:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'imm8'")
                imm = parse_value(args[0], symbols, lineno) & 0xFF
                bs = [op, imm]
            elif fmt == "r":
                if len(args) != 1:
                    raise ValueError(f"Line {lineno}: {mnem} expects 1 register")
                rd = parse_reg(args[0], lineno)
                bs = [op, encode_opr8(rd, 0)]
            elif fmt == "rs":
                if len(args) != 1:
                    raise ValueError(f"Line {lineno}: {mnem} expects 1 source register")
                rs = parse_reg(args[0], lineno)
                bs = [op, encode_opr8(0, rs)]
            elif fmt == "rr":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 2 registers")
                rd = parse_reg(args[0], lineno)
                rs = parse_reg(args[1], lineno)
                bs = [op, encode_opr8(rd, rs)]
            elif fmt == "ri":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'Rd, imm8'")
                rd = parse_reg(args[0], lineno)
                imm = parse_value(args[1], symbols, lineno) & 0xFF
                bs = [op, encode_opr8(rd, 0), imm]
            elif fmt == "rm":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'Rd, [addr16]'")
                rd = parse_reg(args[0], lineno)
                target = parse_value(parse_mem(args[1], lineno), symbols, lineno) & 0xFFFF
                bs = [op, encode_opr8(rd, 0), target & 0xFF, (target >> 8) & 0xFF]
            elif fmt == "mr":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects '[addr16], Rs'")
                target = parse_value(parse_mem(args[0], lineno), symbols, lineno) & 0xFFFF
                rs = parse_reg(args[1], lineno)
                bs = [op, encode_opr8(0, rs), target & 0xFF, (target >> 8) & 0xFF]
            elif fmt == "m":
                if len(args) != 1:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'addr16'")
                target = parse_value(args[0], symbols, lineno) & 0xFFFF
                bs = [op, target & 0xFF, (target >> 8) & 0xFF]
            elif fmt == "r_hl":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'Rd, [R6:R7]'")
                rd = parse_reg(args[0], lineno)
                parse_hl_operand(args[1], lineno)
                bs = [op, encode_opr8(rd, 0)]
            elif fmt == "hl_r":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects '[R6:R7], Rs'")
                parse_hl_operand(args[0], lineno)
                rs = parse_reg(args[1], lineno)
                bs = [op, encode_opr8(0, rs)]
            elif fmt == "r_spi":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'Rd, [SP+imm8]'")
                rd = parse_reg(args[0], lineno)
                off = parse_value(parse_indexed_operand(args[1], ("SP",), lineno), symbols, lineno) & 0xFF
                bs = [op, encode_opr8(rd, 0), off]
            elif fmt == "spi_r":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects '[SP+imm8], Rs'")
                off = parse_value(parse_indexed_operand(args[0], ("SP",), lineno), symbols, lineno) & 0xFF
                rs = parse_reg(args[1], lineno)
                bs = [op, encode_opr8(0, rs), off]
            elif fmt == "r_hli":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects 'Rd, [R6:R7+imm8]'")
                rd = parse_reg(args[0], lineno)
                off = parse_value(parse_indexed_operand(args[1], ("R6:R7", "HL"), lineno), symbols, lineno) & 0xFF
                bs = [op, encode_opr8(rd, 0), off]
            elif fmt == "hli_r":
                if len(args) != 2:
                    raise ValueError(f"Line {lineno}: {mnem} expects '[R6:R7+imm8], Rs'")
                off = parse_value(parse_indexed_operand(args[0], ("R6:R7", "HL"), lineno), symbols, lineno) & 0xFF
                rs = parse_reg(args[1], lineno)
                bs = [op, encode_opr8(0, rs), off]
            else:
                raise AssertionError(f"Unhandled format '{fmt}'")

        for offset, b in enumerate(bs):
            a = addr + offset
            memory[a] = b
            if a > max_addr:
                max_addr = a
        listing.append((addr, bs, raw))

    image = [memory.get(a, 0x00) for a in range(max_addr + 1)] if max_addr >= 0 else []
    return image, listing, symbols


def write_v2_raw(path: Path, data: list[int]):
    lines = ["v2.0 raw"]
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        lines.append(" ".join(f"{b:02x}" for b in chunk))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Zenith CPU Assembler")
    parser.add_argument("input", type=Path, help="Input .asm file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output .hex file")
    parser.add_argument("--list", action="store_true", help="Print assembly listing")
    args = parser.parse_args()

    source = args.input.read_text(encoding="utf-8")
    try:
        image, listing, symbols = assemble(
            source,
            base_dir=args.input.resolve().parent,
            source_name=args.input.name,
        )
    except ValueError as err:
        print(f"Assembly error: {err}", file=sys.stderr)
        sys.exit(1)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_v2_raw(args.output, image)

    if args.list:
        print("LISTING")
        for addr, bs, raw in listing:
            hex_bytes = " ".join(f"{b:02X}" for b in bs).ljust(12)
            print(f"{addr:04X}: {hex_bytes}  {raw}")
        if symbols:
            print("SYMBOLS")
            for name, val in symbols.items():
                print(f"  {name} = 0x{val:04X}")

    print(f"Assembled {len(image)} bytes to {args.output}")


if __name__ == "__main__":
    main()

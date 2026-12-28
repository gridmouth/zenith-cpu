from pathlib import Path

NUM_OPCODES = 256
STEPS_PER_OP = 8
ROM_SIZE = NUM_OPCODES * STEPS_PER_OP
NUM_ROMS = 5

ADDR_NONE = 0
ADDR_PC   = 1
ADDR_MAR  = 2
ADDR_SP   = 3
ADDR_EA   = 4
ADDR_VEC  = 5

DATA_NONE  = 0
DATA_MEM   = 1
DATA_ALU   = 2
DATA_PC_LO = 3
DATA_PC_HI = 4
DATA_EA_LO = 5
DATA_EA_HI = 6
DATA_FLAGS = 7

MEM_WE_N    = (0, 6)
VEC_SEL     = (0, 7)

MAR_HI_WE_N = (1, 0)
FLAG_WE_N   = (1, 1)
EN_ZN_N     = (1, 2)
EN_C_N      = (1, 3)
EN_V_N      = (1, 4)
WB_SEL      = (1, 5)
WE          = (1, 6)
RD_A_SEL    = (1, 7)

PC_INC      = (2, 4)
BRANCH_EN   = (2, 5)
STEP_RST    = (2, 6)
HALT        = (2, 7)

IR_WE_N     = (3, 0)
OPR_WE_N    = (3, 1)
MAR_LO_WE_N = (3, 2)
TMP_WE_N    = (3, 3)
SP_LOAD_N   = (3, 4)
SP_UP       = (3, 5)
SP_DOWN     = (3, 6)
FLAGS_SRC   = (3, 7)

ALU_B_SEL   = (4, 0)
EA_BASE_SEL = (4, 1)
EA_OFF_EN   = (4, 2)
EA_OFF_SIGN = (4, 3)
IE_SET      = (4, 4)
IE_CLR      = (4, 5)
SPARE_0     = (4, 6)
SPARE_1     = (4, 7)

IDLE_WORD = [0x40, 0x1F, 0x00, 0x1F, 0x00]


def make_word(addr_src=ADDR_NONE, data_src=DATA_NONE, active_low=(), active_high=(), alu_op=0):
    word = list(IDLE_WORD)
    word[0] = (word[0] & 0xC0) | (addr_src & 0x07) | ((data_src & 0x07) << 3)
    for rom, bit in active_low:
        word[rom] &= ~(1 << bit)
    for rom, bit in active_high:
        word[rom] |= (1 << bit)
    word[2] = (word[2] & 0xF0) | (alu_op & 0x0F)
    return word


def validate_word(addr, word):
    rom0, _rom1, rom2, rom3, rom4 = word
    addr_src = rom0 & 0x07
    data_src = (rom0 >> 3) & 0x07
    mem_we_n = (rom0 >> 6) & 1

    branch_en = (rom2 >> 5) & 1

    sp_up = (rom3 >> 5) & 1
    sp_down = (rom3 >> 6) & 1

    ie_set = (rom4 >> 4) & 1
    ie_clr = (rom4 >> 5) & 1

    op = addr >> 3
    step = addr & 7
    if not (0 <= addr_src <= ADDR_VEC):
        raise AssertionError(f"Invalid ADDR_SRC={addr_src} at op=0x{op:02X} T{step}")
    if not (0 <= data_src <= DATA_FLAGS):
        raise AssertionError(f"Invalid DATA_SRC={data_src} at op=0x{op:02X} T{step}")
    if data_src == DATA_MEM and mem_we_n == 0:
        raise AssertionError(f"Simultaneous MEM read and write at op=0x{op:02X} T{step}")
    if sp_up == 1 and sp_down == 1:
        raise AssertionError(f"Simultaneous SP_UP and SP_DOWN at op=0x{op:02X} T{step}")
    if ie_set == 1 and ie_clr == 1:
        raise AssertionError(f"Simultaneous IE_SET and IE_CLR at op=0x{op:02X} T{step}")
    if branch_en == 1 and addr_src == ADDR_NONE:
        raise AssertionError(f"BRANCH_EN asserted without ADDR driver at op=0x{op:02X} T{step}")


def build_tables():
    roms = [[IDLE_WORD[i]] * ROM_SIZE for i in range(NUM_ROMS)]

    t0_fetch = make_word(
        addr_src=ADDR_PC,
        data_src=DATA_MEM,
        active_low=[IR_WE_N],
        active_high=[PC_INC],
    )
    t_nop_rst = make_word(active_high=[STEP_RST])
    t_fetch_opr = make_word(
        addr_src=ADDR_PC,
        data_src=DATA_MEM,
        active_low=[OPR_WE_N],
        active_high=[PC_INC],
    )
    t_fetch_tmp = make_word(
        addr_src=ADDR_PC,
        data_src=DATA_MEM,
        active_low=[TMP_WE_N],
        active_high=[PC_INC],
    )
    t_fetch_mar_lo = make_word(
        addr_src=ADDR_PC,
        data_src=DATA_MEM,
        active_low=[MAR_LO_WE_N],
        active_high=[PC_INC],
    )
    t_fetch_mar_hi = make_word(
        addr_src=ADDR_PC,
        data_src=DATA_MEM,
        active_low=[MAR_HI_WE_N],
        active_high=[PC_INC],
    )

    def set_step(op, step, word):
        addr = (op << 3) | step
        for i in range(NUM_ROMS):
            roms[i][addr] = word[i]

    for op in range(NUM_OPCODES):
        set_step(op, 0, t0_fetch)
        for step in range(1, STEPS_PER_OP):
            set_step(op, step, t_nop_rst)

    set_step(0x00, 1, t_nop_rst)

    set_step(0x01, 1, make_word(active_high=[HALT]))

    set_step(0x02, 1, make_word(active_high=[IE_CLR, STEP_RST]))

    set_step(0x03, 1, make_word(active_high=[IE_SET, STEP_RST]))

    set_step(0x06, 1, make_word(active_high=[SP_DOWN]))
    set_step(
        0x06,
        2,
        make_word(
            addr_src=ADDR_SP,
            data_src=DATA_FLAGS,
            active_low=[MEM_WE_N],
            active_high=[STEP_RST],
        ),
    )

    set_step(
        0x07,
        1,
        make_word(
            addr_src=ADDR_SP,
            data_src=DATA_MEM,
            active_low=[FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N],
            active_high=[FLAGS_SRC],
        ),
    )
    set_step(0x07, 2, make_word(active_high=[SP_UP, STEP_RST]))

    set_step(0x10, 1, t_fetch_opr)
    set_step(
        0x10,
        2,
        make_word(active_high=[RD_A_SEL, WE, STEP_RST], alu_op=0xF),
    )

    set_step(0x11, 1, t_fetch_opr)
    set_step(
        0x11,
        2,
        make_word(
            addr_src=ADDR_PC,
            data_src=DATA_MEM,
            active_high=[WB_SEL, WE, PC_INC, STEP_RST],
        ),
    )

    set_step(0x12, 1, t_fetch_opr)
    set_step(0x12, 2, t_fetch_mar_lo)
    set_step(0x12, 3, t_fetch_mar_hi)
    set_step(
        0x12,
        4,
        make_word(
            addr_src=ADDR_MAR,
            data_src=DATA_MEM,
            active_high=[WB_SEL, WE, STEP_RST],
        ),
    )

    set_step(0x13, 1, t_fetch_opr)
    set_step(0x13, 2, t_fetch_mar_lo)
    set_step(0x13, 3, t_fetch_mar_hi)
    set_step(
        0x13,
        4,
        make_word(
            addr_src=ADDR_MAR,
            data_src=DATA_ALU,
            active_low=[MEM_WE_N],
            active_high=[RD_A_SEL, STEP_RST],
            alu_op=0xF,
        ),
    )

    for op in range(0x20, 0x2F):
        alu_op = op & 0x0F
        if op in (0x20, 0x21, 0x2B, 0x2C):
            flags = [FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N]
        elif op in (0x22, 0x23, 0x24, 0x25):
            flags = [FLAG_WE_N, EN_ZN_N]
        elif op in (0x26, 0x27, 0x28, 0x29, 0x2A):
            flags = [FLAG_WE_N, EN_ZN_N, EN_C_N]
        elif op in (0x2D, 0x2E):
            flags = [FLAG_WE_N, EN_ZN_N, EN_V_N]
        else:
            raise AssertionError(f"Unhandled ALU opcode 0x{op:02X}")

        set_step(op, 1, t_fetch_opr)
        set_step(
            op,
            2,
            make_word(
                active_low=flags,
                active_high=[WE, STEP_RST],
                alu_op=alu_op,
            ),
        )

    set_step(0x2F, 1, t_fetch_opr)
    set_step(
        0x2F,
        2,
        make_word(
            active_low=[FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N],
            active_high=[STEP_RST],
            alu_op=0x1,
        ),
    )

    for op in range(0x30, 0x3F):
        set_step(op, 1, t_fetch_mar_lo)
        set_step(op, 2, t_fetch_mar_hi)
        set_step(op, 3, make_word(addr_src=ADDR_MAR, active_high=[BRANCH_EN, STEP_RST]))

    set_step(0x40, 1, t_fetch_mar_lo)
    set_step(0x40, 2, t_fetch_mar_hi)
    set_step(0x40, 3, make_word(active_high=[SP_DOWN]))
    set_step(0x40, 4, make_word(addr_src=ADDR_SP, data_src=DATA_PC_HI, active_low=[MEM_WE_N]))
    set_step(0x40, 5, make_word(active_high=[SP_DOWN]))
    set_step(0x40, 6, make_word(addr_src=ADDR_SP, data_src=DATA_PC_LO, active_low=[MEM_WE_N]))
    set_step(0x40, 7, make_word(addr_src=ADDR_MAR, active_high=[BRANCH_EN, STEP_RST]))

    set_step(0x41, 1, t_fetch_opr)
    set_step(0x41, 2, make_word(active_high=[SP_DOWN]))
    set_step(
        0x41,
        3,
        make_word(
            addr_src=ADDR_SP,
            data_src=DATA_ALU,
            active_low=[MEM_WE_N],
            active_high=[RD_A_SEL, STEP_RST],
            alu_op=0xF,
        ),
    )

    set_step(0x42, 1, t_fetch_opr)
    set_step(
        0x42,
        2,
        make_word(
            addr_src=ADDR_SP,
            data_src=DATA_MEM,
            active_high=[WB_SEL, WE],
        ),
    )
    set_step(0x42, 3, make_word(active_high=[SP_UP, STEP_RST]))

    set_step(0x43, 1, t_fetch_mar_lo)
    set_step(0x43, 2, t_fetch_mar_hi)
    set_step(0x43, 3, make_word(active_low=[SP_LOAD_N], active_high=[STEP_RST]))

    set_step(0x44, 1, make_word(data_src=DATA_EA_LO, active_low=[MAR_LO_WE_N], active_high=[EA_BASE_SEL]))
    set_step(0x44, 2, make_word(data_src=DATA_EA_HI, active_low=[MAR_HI_WE_N], active_high=[EA_BASE_SEL]))
    set_step(0x44, 3, make_word(active_low=[SP_LOAD_N], active_high=[STEP_RST]))

    set_step(0x45, 1, t_fetch_tmp)
    set_step(
        0x45,
        2,
        make_word(data_src=DATA_EA_LO, active_low=[MAR_LO_WE_N], active_high=[EA_OFF_EN, EA_OFF_SIGN]),
    )
    set_step(
        0x45,
        3,
        make_word(data_src=DATA_EA_HI, active_low=[MAR_HI_WE_N], active_high=[EA_OFF_EN, EA_OFF_SIGN]),
    )
    set_step(0x45, 4, make_word(active_low=[SP_LOAD_N], active_high=[STEP_RST]))

    set_step(0x46, 1, t_fetch_opr)
    set_step(
        0x46,
        2,
        make_word(data_src=DATA_EA_LO, active_high=[WB_SEL, WE, STEP_RST]),
    )

    set_step(0x47, 1, t_fetch_opr)
    set_step(
        0x47,
        2,
        make_word(data_src=DATA_EA_HI, active_high=[WB_SEL, WE, STEP_RST]),
    )

    set_step(0x50, 1, t_fetch_opr)
    set_step(
        0x50,
        2,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_MEM,
            active_high=[EA_BASE_SEL, WB_SEL, WE, STEP_RST],
        ),
    )

    set_step(0x51, 1, t_fetch_opr)
    set_step(
        0x51,
        2,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_ALU,
            active_low=[MEM_WE_N],
            active_high=[EA_BASE_SEL, RD_A_SEL, STEP_RST],
            alu_op=0xF,
        ),
    )

    set_step(0x52, 1, t_fetch_opr)
    set_step(0x52, 2, t_fetch_tmp)
    set_step(
        0x52,
        3,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_MEM,
            active_high=[EA_OFF_EN, WB_SEL, WE, STEP_RST],
        ),
    )

    set_step(0x53, 1, t_fetch_opr)
    set_step(0x53, 2, t_fetch_tmp)
    set_step(
        0x53,
        3,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_ALU,
            active_low=[MEM_WE_N],
            active_high=[EA_OFF_EN, RD_A_SEL, STEP_RST],
            alu_op=0xF,
        ),
    )

    set_step(0x54, 1, t_fetch_opr)
    set_step(0x54, 2, t_fetch_tmp)
    set_step(
        0x54,
        3,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_MEM,
            active_high=[EA_BASE_SEL, EA_OFF_EN, WB_SEL, WE, STEP_RST],
        ),
    )

    set_step(0x55, 1, t_fetch_opr)
    set_step(0x55, 2, t_fetch_tmp)
    set_step(
        0x55,
        3,
        make_word(
            addr_src=ADDR_EA,
            data_src=DATA_ALU,
            active_low=[MEM_WE_N],
            active_high=[EA_BASE_SEL, EA_OFF_EN, RD_A_SEL, STEP_RST],
            alu_op=0xF,
        ),
    )

    imm_alu_specs = [
        (0x60, 0x0, [FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N], [ALU_B_SEL, WE, STEP_RST]),
        (0x61, 0x1, [FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N], [ALU_B_SEL, WE, STEP_RST]),
        (0x62, 0x2, [FLAG_WE_N, EN_ZN_N],                 [ALU_B_SEL, WE, STEP_RST]),
        (0x63, 0x3, [FLAG_WE_N, EN_ZN_N],                 [ALU_B_SEL, WE, STEP_RST]),
        (0x64, 0x4, [FLAG_WE_N, EN_ZN_N],                 [ALU_B_SEL, WE, STEP_RST]),
        (0x65, 0x1, [FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N], [ALU_B_SEL, STEP_RST]),
    ]
    for op, alu_op, active_low, active_high in imm_alu_specs:
        set_step(op, 1, t_fetch_opr)
        set_step(op, 2, t_fetch_tmp)
        set_step(op, 3, make_word(active_low=active_low, active_high=active_high, alu_op=alu_op))

    set_step(0x70, 1, make_word(addr_src=ADDR_SP, data_src=DATA_MEM, active_low=[MAR_LO_WE_N]))
    set_step(0x70, 2, make_word(active_high=[SP_UP]))
    set_step(0x70, 3, make_word(addr_src=ADDR_SP, data_src=DATA_MEM, active_low=[MAR_HI_WE_N]))
    set_step(0x70, 4, make_word(active_high=[SP_UP]))
    set_step(0x70, 5, make_word(addr_src=ADDR_MAR, active_high=[BRANCH_EN, STEP_RST]))

    set_step(
        0x80,
        1,
        make_word(
            addr_src=ADDR_EA,
            active_high=[EA_BASE_SEL, BRANCH_EN, STEP_RST],
        ),
    )

    set_step(0x90, 1, make_word(active_high=[SP_DOWN, IE_CLR]))
    set_step(0x90, 2, make_word(addr_src=ADDR_SP, data_src=DATA_PC_HI, active_low=[MEM_WE_N]))
    set_step(0x90, 3, make_word(active_high=[SP_DOWN]))
    set_step(0x90, 4, make_word(addr_src=ADDR_SP, data_src=DATA_PC_LO, active_low=[MEM_WE_N]))
    set_step(0x90, 5, make_word(active_high=[SP_DOWN]))
    set_step(0x90, 6, make_word(addr_src=ADDR_SP, data_src=DATA_FLAGS, active_low=[MEM_WE_N]))
    set_step(
        0x90,
        7,
        make_word(addr_src=ADDR_VEC, active_high=[VEC_SEL, BRANCH_EN, STEP_RST]),
    )

    set_step(
        0xA0,
        1,
        make_word(
            addr_src=ADDR_SP,
            data_src=DATA_MEM,
            active_low=[FLAG_WE_N, EN_ZN_N, EN_C_N, EN_V_N],
            active_high=[FLAGS_SRC],
        ),
    )
    set_step(0xA0, 2, make_word(active_high=[SP_UP]))
    set_step(0xA0, 3, make_word(addr_src=ADDR_SP, data_src=DATA_MEM, active_low=[MAR_LO_WE_N]))
    set_step(0xA0, 4, make_word(active_high=[SP_UP]))
    set_step(0xA0, 5, make_word(addr_src=ADDR_SP, data_src=DATA_MEM, active_low=[MAR_HI_WE_N]))
    set_step(0xA0, 6, make_word(active_high=[SP_UP, IE_SET]))
    set_step(0xA0, 7, make_word(addr_src=ADDR_MAR, active_high=[BRANCH_EN, STEP_RST]))

    set_step(0xF0, 1, make_word(active_high=[SP_DOWN, IE_CLR]))
    set_step(0xF0, 2, make_word(addr_src=ADDR_SP, data_src=DATA_PC_HI, active_low=[MEM_WE_N]))
    set_step(0xF0, 3, make_word(active_high=[SP_DOWN]))
    set_step(0xF0, 4, make_word(addr_src=ADDR_SP, data_src=DATA_PC_LO, active_low=[MEM_WE_N]))
    set_step(0xF0, 5, make_word(active_high=[SP_DOWN]))
    set_step(0xF0, 6, make_word(addr_src=ADDR_SP, data_src=DATA_FLAGS, active_low=[MEM_WE_N]))
    set_step(
        0xF0,
        7,
        make_word(addr_src=ADDR_VEC, active_high=[BRANCH_EN, STEP_RST]),
    )

    for addr in range(ROM_SIZE):
        validate_word(addr, [roms[i][addr] for i in range(NUM_ROMS)])

    spot_checks = {
        0x000: [0x49, 0x1F, 0x10, 0x1E, 0x00],
        0x009: [0x40, 0x1F, 0x80, 0x1F, 0x00],
        0x011: [0x40, 0x1F, 0x40, 0x1F, 0x20],
        0x019: [0x40, 0x1F, 0x40, 0x1F, 0x10],
        0x032: [0x3B, 0x1F, 0x40, 0x1F, 0x00],
        0x039: [0x4B, 0x01, 0x00, 0x9F, 0x00],
        0x102: [0x40, 0x41, 0x40, 0x1F, 0x00],
        0x2A3: [0x4C, 0x7F, 0x40, 0x1F, 0x06],
        0x401: [0x44, 0x1F, 0x60, 0x1F, 0x02],
        0x487: [0xC5, 0x1F, 0x60, 0x1F, 0x00],
        0x506: [0x40, 0x1F, 0x00, 0x3F, 0x10],
        0x787: [0x45, 0x1F, 0x60, 0x1F, 0x00],
    }
    for addr, expected in spot_checks.items():
        actual = [roms[i][addr] for i in range(NUM_ROMS)]
        if actual != expected:
            raise AssertionError(
                f"Spot check failed at 0x{addr:03X}: "
                f"actual={[f'{x:02X}' for x in actual]} != expected={[f'{x:02X}' for x in expected]}"
            )

    return roms


def write_v2_raw(path: Path, data: list[int]):
    lines = ["v2.0 raw"]
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        lines.append(" ".join(f"{b:02x}" for b in chunk))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    out_dir = Path(__file__).resolve().parent / "microcode"
    out_dir.mkdir(parents=True, exist_ok=True)

    roms = build_tables()
    for i, data in enumerate(roms):
        out_path = out_dir / f"ucode_rom{i}.hex"
        write_v2_raw(out_path, data)
        print(f"Wrote {out_path} ({len(data)} bytes)")

    print("Validation passed")


if __name__ == "__main__":
    main()

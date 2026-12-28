start:
    LDSP 0xFE00

banner:
    LDI R0, 0x5A
    CALL putc
    LDI R0, 0x45
    CALL putc
    LDI R0, 0x4E
    CALL putc
    LDI R0, 0x49
    CALL putc
    LDI R0, 0x54
    CALL putc
    LDI R0, 0x48
    CALL putc
    LDI R0, 0x3E
    CALL putc
    LDI R0, 0x20
    CALL putc

echo_loop:
    CALL getc
    LDI R3, 0x7E
    CMP R0, R3
    JZ do_clear
    CALL putc
    JMP echo_loop

do_clear:
    ST [0xFE03], R0
    JMP banner

putc:
    LD R1, [0xFE01]
    LDI R2, 0x02
    AND R1, R2
    JZ putc
    ST [0xFE00], R0
    RET

getc:
    LD R1, [0xFE01]
    LDI R2, 0x01
    AND R1, R2
    JZ getc
    LD R0, [0xFE02]
    RET

.org 0x0000

start:
    LDSP 0xFE00

    LDI R0, 0x12
    LDI R1, 0x34
    PUSH R0
    PUSH R1
    POP R2
    POP R3

    LDI R5, 0x34
    CMP R2, R5
    JNZ fail
    LDI R5, 0x12
    CMP R3, R5
    JNZ fail

    LDI R0, 0x05
    LDI R4, 0x77
    CALL outer

    LDI R5, 0x18
    CMP R0, R5
    JNZ fail
    LDI R5, 0x77
    CMP R4, R5
    JNZ fail

    ST [0x4000], R0
    LDI R5, 0xAA
    ST [0x4001], R5
    HLT

fail:
    LDI R5, 0xEE
    ST [0x4001], R5
    HLT

outer:
    PUSH R4
    LDI R4, 0x03
    CALL inner
    ADD R0, R4
    POP R4
    RET

inner:
    LDI R6, 0x10
    ADD R0, R6
    RET

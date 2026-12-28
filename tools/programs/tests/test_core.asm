.org 0x0000

start:
    LDI R0, 0x00
    LDI R1, 0x05

loop:
    ADD R0, R1
    DEC R1
    JNZ loop

    ST [0x4000], R0
    MOV R3, R0
    LDI R0, 0x00
    LD R4, [0x4000]

    CMP R3, R4
    JZ pass

fail:
    LDI R2, 0xEE
    ST [0x4001], R2
    HLT

pass:
    LDI R2, 0xAA
    ST [0x4001], R2
    HLT

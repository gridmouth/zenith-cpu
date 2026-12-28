.org 0x0000

start:
    LDSP 0xFE00

    LDI R6, <msg_hdr
    LDI R7, >msg_hdr
    CALL puts

    LDI R0, 0x10
    ADDI R0, 0x05
    CMPI R0, 0x15
    JNZ fail
    SUBI R0, 0x07
    CMPI R0, 0x0E
    JNZ fail
    ANDI R0, 0x0A
    CMPI R0, 0x0A
    JNZ fail
    ORI R0, 0x51
    CMPI R0, 0x5B
    JNZ fail
    XORI R0, 0xFF
    CMPI R0, 0xA4
    JNZ fail

    LDI R6, 0x00
    LDI R7, 0x40
    LDI R0, 0x3C
    STP [R6:R7], R0
    LDP R1, [R6:R7]
    CMPI R1, 0x3C
    JNZ fail

    LDI R6, 0xF8
    LDI R7, 0x40
    LDI R0, 0x99
    STX [R6:R7+0x10], R0
    LD R1, [0x4108]
    CMPI R1, 0x99
    JNZ fail
    LDX R2, [R6:R7+0x10]
    CMPI R2, 0x99
    JNZ fail

    ADDSP -4
    RDSPL R0
    CMPI R0, 0xFC
    JNZ fail
    RDSPH R1
    CMPI R1, 0xFD
    JNZ fail

    LDI R0, 0x11
    LDI R1, 0x22
    LDI R2, 0x33
    LDI R3, 0x44
    STS [SP+0], R0
    STS [SP+1], R1
    STS [SP+2], R2
    STS [SP+3], R3

    LDS R4, [SP+0]
    CMPI R4, 0x11
    JNZ fail
    LDS R4, [SP+1]
    CMPI R4, 0x22
    JNZ fail
    LDS R4, [SP+2]
    CMPI R4, 0x33
    JNZ fail
    LDS R4, [SP+3]
    CMPI R4, 0x44
    JNZ fail

    ADDSP 4
    RDSPL R0
    CMPI R0, 0x00
    JNZ fail
    RDSPH R1
    CMPI R1, 0xFE
    JNZ fail

    LDI R6, 0x80
    LDI R7, 0xFD
    LDSP_HL
    RDSPL R0
    CMPI R0, 0x80
    JNZ fail
    RDSPH R1
    CMPI R1, 0xFD
    JNZ fail
    LDI R6, 0x00
    LDI R7, 0xFE
    LDSP_HL

    LDI R6, <pass_target
    LDI R7, >pass_target
    JMP_HL

fail:
    LDI R6, <msg_fail
    LDI R7, >msg_fail
    CALL puts
    LDI R5, 0xEE
    ST [0x4001], R5
    HLT

pass_target:
    LDI R6, <msg_pass
    LDI R7, >msg_pass
    CALL puts
    LDI R5, 0xAA
    ST [0x4001], R5
    HLT

puts:
    LDP R0, [R6:R7]
    CMPI R0, 0x00
    JZ puts_done
    CALL putc
    LDI R2, 0x00
    ADDI R6, 1
    ADC R7, R2
    JMP puts
puts_done:
    RET

putc:
    LD R1, [0xFE01]
    ANDI R1, 0x02
    JZ putc
    ST [0xFE00], R0
    RET

msg_hdr:  .asciiz "Addressing Test: "
msg_pass: .asciiz "Pass\n"
msg_fail: .asciiz "Fail\n"

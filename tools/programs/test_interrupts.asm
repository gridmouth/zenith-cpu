.org 0x0000
    JMP start

.org 0x0004
    JMP irq_handler

.org 0x0008
    JMP swi_handler

.org 0x0010
start:
    LDSP 0xFE00
    LDI R0, 0x01
    ST [0xFE03], R0

    LDI R0, 0x80
    ADDI R0, 0x80
    PUSHF
    LDS R1, [SP+0]
    CMPI R1, 0x0D
    JNZ fail

    LDI R0, 0x01
    ADDI R0, 0x01

    POPF
    JNZ fail
    JN fail
    JNC fail
    JNV fail

    CLI
    LDI R0, 0x00
    ST [0x4100], R0

    LDI R0, 0xFF
    ADDI R0, 0x01
    SWI

    JNZ fail
    JN fail
    JNC fail
    JV fail

    LD R0, [0x4100]
    CMPI R0, 0x5A
    JNZ fail

    LDI R6, <msg_prompt
    LDI R7, >msg_prompt
    CALL print_str

    LDI R0, 0x00
    ST [0x4101], R0
    CLI
    SEI

wait_irq:
    LD R0, [0x4101]
    CMPI R0, 0xA5
    JNZ wait_irq

    CLI

    RDSPL R0
    CMPI R0, 0x00
    JNZ fail
    RDSPH R0
    CMPI R0, 0xFE
    JNZ fail

    LDI R6, <msg_pass
    LDI R7, >msg_pass
    CALL print_str
    HLT

fail:
    LDI R6, <msg_fail
    LDI R7, >msg_fail
    CALL print_str
    HLT

swi_handler:
    PUSH R0
    LDI R0, 0x5A
    ST [0x4100], R0
    LDI R0, 0x02
    ADDI R0, 0x03
    POP R0
    IRET

irq_handler:
    PUSH R0
    LDI R0, 0xA5
    ST [0x4101], R0
    LDI R0, 0x00
    CMPI R0, 0x00
    POP R0
    IRET

print_str:
    PUSH R0
print_loop:
    LDP R0, [R6:R7]
    CMPI R0, 0x00
    JZ print_done
    ST [0xFE00], R0
    ADDI R6, 0x01
    JNC print_loop
    ADDI R7, 0x01
    JMP print_loop
print_done:
    POP R0
    RET

msg_prompt:
    .asciiz "SWI OK - PULSE IRQ\n"
msg_pass:
    .asciiz "Interrupt Test: Pass\n"
msg_fail:
    .asciiz "Fail\n"

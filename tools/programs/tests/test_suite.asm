.include "../defs.asm"

.org 0x0000
    JMP start

.org 0x0004
    JMP irq_handler

.org 0x0008
    JMP swi_handler

.org 0x0010
start:
    CLI
    LDSP STACK_TOP
    LDI R0, 0x01
    ST [CON_CTRL], R0

    LDI R0, 0x10
    LDI R1, 0x05
    ADD R0, R1
    CMPI R0, 0x15
    JNZ fail

    LDI R1, 0x07
    SUB R0, R1
    CMPI R0, 0x0E
    JNZ fail

    LDI R1, 0x0A
    AND R0, R1
    CMPI R0, 0x0A
    JNZ fail

    LDI R1, 0x51
    OR R0, R1
    CMPI R0, 0x5B
    JNZ fail

    LDI R1, 0xFF
    XOR R0, R1
    CMPI R0, 0xA4
    JNZ fail

    NOT R0
    CMPI R0, 0x5B
    JNZ fail

    LDI R0, 0x81
    SHL R0
    JNC fail
    CMPI R0, 0x02
    JNZ fail

    LDI R0, 0x81
    SHR R0
    JNC fail
    CMPI R0, 0x40
    JNZ fail

    LDI R0, 0x82
    ASR R0
    JC fail
    CMPI R0, 0xC1
    JNZ fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x40
    RCL R0
    JC fail
    CMPI R0, 0x81
    JNZ fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x02
    RCR R0
    JC fail
    CMPI R0, 0x81
    JNZ fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x05
    LDI R1, 0x03
    ADC R0, R1
    CMPI R0, 0x09
    JNZ fail

    LDI R0, 0x01
    SUBI R0, 0x02
    LDI R0, 0x0A
    LDI R1, 0x03
    SBC R0, R1
    CMPI R0, 0x06
    JNZ fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x01
    INC R0
    JNC fail
    CMPI R0, 0x02
    JNZ fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x05
    DEC R0
    JNC fail
    CMPI R0, 0x04
    JNZ fail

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

    LDI R6, <msg_alu
    LDI R7, >msg_alu
    CALL puts

    LDI R0, 0x05
    LDI R1, 0x05
    CMP R0, R1
    JZ br_ok1
    JMP fail
br_ok1:
    JNZ fail
    JC br_ok2
    JMP fail
br_ok2:
    JNC fail
    JNN br_ok3
    JMP fail
br_ok3:
    JN fail
    JNV br_ok4
    JMP fail
br_ok4:
    JV fail

    LDI R0, 0x80
    ADDI R0, 0x80
    JV br_ok5
    JMP fail
br_ok5:
    JNV fail

    LDI R0, 0xFF
    LDI R1, 0x01
    CMP R0, R1
    JL br_ok6
    JMP fail
br_ok6:
    JGE fail
    JLE br_ok7
    JMP fail
br_ok7:
    JG fail
    JA br_ok8
    JMP fail
br_ok8:
    JBE fail

    LDI R0, 0x01
    LDI R1, 0xFF
    CMP R0, R1
    JG br_ok9
    JMP fail
br_ok9:
    JLE fail
    JGE br_ok10
    JMP fail
br_ok10:
    JL fail
    JBE br_ok11
    JMP fail
br_ok11:
    JA fail

    LDI R0, 0x80
    CMPI R0, 0x00
    JN br_ok12
    JMP fail
br_ok12:
    JNN fail

    LDI R6, <msg_branch
    LDI R7, >msg_branch
    CALL puts

    LDI R0, 0x5A
    MOV R1, R0
    ST [0x4000], R1
    LDI R2, 0xA5
    ST [0x4123], R2
    LD R3, [0x4000]
    CMPI R3, 0x5A
    JNZ fail
    LD R4, [0x4123]
    CMPI R4, 0xA5
    JNZ fail

    LD R0, [0x0000]
    LDI R1, 0xFF
    ST [0x0000], R1
    LD R2, [0x0000]
    CMP R0, R2
    JNZ fail

    LDI R6, <msg_mem
    LDI R7, >msg_mem
    CALL puts

    LDI R0, 0x12
    LDI R1, 0x34
    PUSH R0
    PUSH R1
    POP R2
    POP R3
    CMPI R2, 0x34
    JNZ fail
    CMPI R3, 0x12
    JNZ fail

    LDI R0, 0x05
    LDI R4, 0x77
    CALL stack_outer
    CMPI R0, 0x18
    JNZ fail
    CMPI R4, 0x77
    JNZ fail

    ADDSP -4
    RDSPL R0
    CMPI R0, 0xFC
    JNZ fail
    RDSPH R1
    CMPI R1, 0xFD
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

    LDI R6, <msg_stack
    LDI R7, >msg_stack
    CALL puts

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

    LDI R6, <addr_jmp_ok
    LDI R7, >addr_jmp_ok
    JMP_HL
    JMP fail
addr_jmp_ok:
    LDI R6, <msg_addr
    LDI R7, >msg_addr
    CALL puts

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

    LDI R6, <msg_flags
    LDI R7, >msg_flags
    CALL puts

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

    LDI R6, <msg_swi
    LDI R7, >msg_swi
    CALL puts

    LDI R0, 0x00
    ST [0x4101], R0
    CLI
    LDI R6, <msg_pulse
    LDI R7, >msg_pulse
    CALL puts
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

    LDI R6, <msg_irq
    LDI R7, >msg_irq
    CALL puts

    LDI R6, <msg_all
    LDI R7, >msg_all
    CALL puts

    LDI R5, 0xAA
    ST [0x4001], R5
    HLT

fail:
    LDI R6, <msg_fail
    LDI R7, >msg_fail
    CALL puts
    LDI R5, 0xEE
    ST [0x4001], R5
    HLT

stack_outer:
    PUSH R4
    LDI R4, 0x03
    CALL stack_inner
    ADD R0, R4
    POP R4
    RET

stack_inner:
    LDI R5, 0x10
    ADD R0, R5
    RET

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

puts:
    PUSH R0
puts_loop:
    LDP R0, [R6:R7]
    CMPI R0, 0x00
    JZ puts_done
    CALL putc
    ADDI R6, 0x01
    JNC puts_loop
    ADDI R7, 0x01
    JMP puts_loop
puts_done:
    POP R0
    RET

putc:
    PUSH R1
putc_wait:
    LD R1, [CON_STATUS]
    ANDI R1, 0x02
    JZ putc_wait
    ST [CON_TX], R0
    POP R1
    RET

msg_alu:    .asciiz "ALU Test: Pass\n"
msg_branch: .asciiz "Branch Test: Pass\n"
msg_mem:    .asciiz "Memory Test: Pass\n"
msg_stack:  .asciiz "Stack Test: Pass\n"
msg_addr:   .asciiz "Addressing Test: Pass\n"
msg_flags:  .asciiz "Flags Test: Pass\n"
msg_swi:    .asciiz "SWI Test: Pass\n"
msg_pulse:  .asciiz "Pulse IRQ...\n"
msg_irq:    .asciiz "IRQ Test: Pass\n"
msg_all:    .asciiz "All Tests: Pass\n"
msg_fail:   .asciiz "Fail\n"

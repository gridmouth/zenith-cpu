.include "defs.asm"

.org 0x0000
    JMP start

.org 0x0004
    JMP IRQ_HOOK

.org 0x0008
    JMP swi_entry

.org 0x0010
start:
    CLI
    LDSP STACK_TOP

    LDI R0, 0xA0
    ST [IRQ_HOOK], R0
    LDI R0, 0x00
    ST [0x4005], R0
    ST [0x4006], R0

    LDI R0, 1
    ST [CON_CTRL], R0
    LDI R6, <msg_banner
    LDI R7, >msg_banner
    CALL puts

    SEI

mon_loop:
    LDI R6, <msg_prompt
    LDI R7, >msg_prompt
    CALL puts

    LDI R6, <LINE_BUF
    LDI R7, >LINE_BUF
    LDI R1, LINE_MAX
    CALL gets

    LDI R6, <LINE_BUF
    LDI R7, >LINE_BUF
    CALL skip_spaces

    LDP R0, [R6:R7]
    CMPI R0, 0x00
    JZ mon_loop

    CMPI R0, 'a'
    JB cmd_upper_done
    CMPI R0, 'z'
    JA cmd_upper_done
    SUBI R0, 0x20
cmd_upper_done:
    MOV R4, R0

cmd_skip_word:
    LDP R0, [R6:R7]
    CMPI R0, 0x00
    JZ cmd_dispatch
    CMPI R0, ' '
    JZ cmd_dispatch
    CALL inc_hl
    JMP cmd_skip_word

cmd_dispatch:
    CMPI R4, 'H'
    JZ cmd_help
    CMPI R4, 'C'
    JZ cmd_clear
    CMPI R4, 'D'
    JZ cmd_dump
    CMPI R4, 'W'
    JZ cmd_write
    CMPI R4, 'L'
    JZ cmd_load
    CMPI R4, 'G'
    JZ cmd_go
    CMPI R4, 'R'
    JZ cmd_go
    CMPI R4, 'T'
    JZ cmd_test
    JMP cmd_err

cmd_help:
    LDI R6, <msg_help
    LDI R7, >msg_help
    CALL puts
    JMP mon_loop

cmd_clear:
    LDI R0, 1
    ST [CON_CTRL], R0
    LDI R6, <msg_banner
    LDI R7, >msg_banner
    CALL puts
    JMP mon_loop

cmd_test:
    LDI R0, 0x10
    LDI R1, 0x05
    ADD R0, R1
    CMPI R0, 0x15
    JNZ test_fail

    LDI R1, 0x07
    SUB R0, R1
    CMPI R0, 0x0E
    JNZ test_fail

    LDI R1, 0x0A
    AND R0, R1
    CMPI R0, 0x0A
    JNZ test_fail

    LDI R1, 0x51
    OR R0, R1
    CMPI R0, 0x5B
    JNZ test_fail

    LDI R1, 0xFF
    XOR R0, R1
    CMPI R0, 0xA4
    JNZ test_fail

    NOT R0
    CMPI R0, 0x5B
    JNZ test_fail

    LDI R0, 0x81
    SHL R0
    JNC test_fail
    CMPI R0, 0x02
    JNZ test_fail

    LDI R0, 0x81
    SHR R0
    JNC test_fail
    CMPI R0, 0x40
    JNZ test_fail

    LDI R0, 0x82
    ASR R0
    JC test_fail
    CMPI R0, 0xC1
    JNZ test_fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x40
    RCL R0
    JC test_fail
    CMPI R0, 0x81
    JNZ test_fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x02
    RCR R0
    JC test_fail
    CMPI R0, 0x81
    JNZ test_fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x05
    LDI R1, 0x03
    ADC R0, R1
    CMPI R0, 0x09
    JNZ test_fail

    LDI R0, 0x01
    SUBI R0, 0x02
    LDI R0, 0x0A
    LDI R1, 0x03
    SBC R0, R1
    CMPI R0, 0x06
    JNZ test_fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x01
    INC R0
    JNC test_fail
    CMPI R0, 0x02
    JNZ test_fail

    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, 0x05
    DEC R0
    JNC test_fail
    CMPI R0, 0x04
    JNZ test_fail

    LDI R0, 0x10
    ADDI R0, 0x05
    CMPI R0, 0x15
    JNZ test_fail
    SUBI R0, 0x07
    CMPI R0, 0x0E
    JNZ test_fail
    ANDI R0, 0x0A
    CMPI R0, 0x0A
    JNZ test_fail
    ORI R0, 0x51
    CMPI R0, 0x5B
    JNZ test_fail
    XORI R0, 0xFF
    CMPI R0, 0xA4
    JNZ test_fail

    LDI R6, <msg_t_alu
    LDI R7, >msg_t_alu
    CALL puts

    LDI R0, 0x05
    LDI R1, 0x05
    CMP R0, R1
    JZ t_br_ok1
    JMP test_fail
t_br_ok1:
    JNZ test_fail
    JC t_br_ok2
    JMP test_fail
t_br_ok2:
    JNC test_fail
    JNN t_br_ok3
    JMP test_fail
t_br_ok3:
    JN test_fail
    JNV t_br_ok4
    JMP test_fail
t_br_ok4:
    JV test_fail

    LDI R0, 0x80
    ADDI R0, 0x80
    JV t_br_ok5
    JMP test_fail
t_br_ok5:
    JNV test_fail

    LDI R0, 0xFF
    LDI R1, 0x01
    CMP R0, R1
    JL t_br_ok6
    JMP test_fail
t_br_ok6:
    JGE test_fail
    JLE t_br_ok7
    JMP test_fail
t_br_ok7:
    JG test_fail
    JA t_br_ok8
    JMP test_fail
t_br_ok8:
    JBE test_fail

    LDI R0, 0x01
    LDI R1, 0xFF
    CMP R0, R1
    JG t_br_ok9
    JMP test_fail
t_br_ok9:
    JLE test_fail
    JGE t_br_ok10
    JMP test_fail
t_br_ok10:
    JL test_fail
    JBE t_br_ok11
    JMP test_fail
t_br_ok11:
    JA test_fail

    LDI R0, 0x80
    CMPI R0, 0x00
    JN t_br_ok12
    JMP test_fail
t_br_ok12:
    JNN test_fail

    LDI R6, <msg_t_branch
    LDI R7, >msg_t_branch
    CALL puts

    LDI R0, 0x5A
    MOV R1, R0
    ST [0x4110], R1
    LDI R2, 0xA5
    ST [0x4123], R2
    LD R3, [0x4110]
    CMPI R3, 0x5A
    JNZ test_fail
    LD R4, [0x4123]
    CMPI R4, 0xA5
    JNZ test_fail

    LD R0, [0x0000]
    LDI R1, 0xFF
    ST [0x0000], R1
    LD R2, [0x0000]
    CMP R0, R2
    JNZ test_fail

    LDI R6, <msg_t_mem
    LDI R7, >msg_t_mem
    CALL puts

    LDI R0, 0x12
    LDI R1, 0x34
    PUSH R0
    PUSH R1
    POP R2
    POP R3
    CMPI R2, 0x34
    JNZ test_fail
    CMPI R3, 0x12
    JNZ test_fail

    LDI R0, 0x05
    LDI R4, 0x77
    CALL test_outer
    CMPI R0, 0x18
    JNZ test_fail
    CMPI R4, 0x77
    JNZ test_fail

    ADDSP -4
    RDSPL R0
    CMPI R0, 0xFC
    JNZ test_fail
    RDSPH R1
    CMPI R1, 0xFD
    JNZ test_fail
    ADDSP 4
    RDSPL R0
    CMPI R0, 0x00
    JNZ test_fail
    RDSPH R1
    CMPI R1, 0xFE
    JNZ test_fail

    LDI R6, 0x80
    LDI R7, 0xFD
    LDSP_HL
    RDSPL R0
    CMPI R0, 0x80
    JNZ test_fail
    RDSPH R1
    CMPI R1, 0xFD
    JNZ test_fail
    LDI R6, 0x00
    LDI R7, 0xFE
    LDSP_HL

    LDI R6, <msg_t_stack
    LDI R7, >msg_t_stack
    CALL puts

    LDI R6, 0x00
    LDI R7, 0x41
    LDI R0, 0x3C
    STP [R6:R7], R0
    LDP R1, [R6:R7]
    CMPI R1, 0x3C
    JNZ test_fail

    LDI R6, 0xF8
    LDI R7, 0x41
    LDI R0, 0x99
    STX [R6:R7+0x10], R0
    LD R1, [0x4208]
    CMPI R1, 0x99
    JNZ test_fail
    LDX R2, [R6:R7+0x10]
    CMPI R2, 0x99
    JNZ test_fail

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
    JNZ test_fail
    LDS R4, [SP+1]
    CMPI R4, 0x22
    JNZ test_fail
    LDS R4, [SP+2]
    CMPI R4, 0x33
    JNZ test_fail
    LDS R4, [SP+3]
    CMPI R4, 0x44
    JNZ test_fail
    ADDSP 4

    LDI R6, <t_addr_jmp_ok
    LDI R7, >t_addr_jmp_ok
    JMP_HL
    JMP test_fail
t_addr_jmp_ok:
    LDI R6, <msg_t_addr
    LDI R7, >msg_t_addr
    CALL puts

    LDI R0, 0x80
    ADDI R0, 0x80
    PUSHF
    LDS R1, [SP+0]
    CMPI R1, 0x0D
    JNZ test_fail
    LDI R0, 0x01
    ADDI R0, 0x01
    POPF
    JNZ test_fail
    JN test_fail
    JNC test_fail
    JNV test_fail

    LDI R6, <msg_t_flags
    LDI R7, >msg_t_flags
    CALL puts

    LDI R6, <msg_t_swi
    LDI R7, >msg_t_swi
    LDI R0, 0xFF
    ADDI R0, 0x01
    LDI R0, SYS_PUTS
    SWI
    JNZ test_fail
    JN test_fail
    JNC test_fail
    JV test_fail

    CLI
    LDI R0, 0x00
    ST [0x4101], R0
    LDI R0, 0x30
    ST [IRQ_HOOK], R0
    LDI R0, <test_irq_isr
    ST [0x4005], R0
    LDI R0, >test_irq_isr
    ST [0x4006], R0

    LDI R6, <msg_t_pulse
    LDI R7, >msg_t_pulse
    CALL puts
    SEI

test_wait_irq:
    LD R0, [0x4101]
    CMPI R0, 0xA5
    JNZ test_wait_irq

    CLI
    LDI R0, 0xA0
    ST [IRQ_HOOK], R0
    LDI R0, 0x00
    ST [0x4005], R0
    ST [0x4006], R0
    SEI

    RDSPL R0
    CMPI R0, 0x00
    JNZ test_fail
    RDSPH R0
    CMPI R0, 0xFE
    JNZ test_fail

    LDI R6, <msg_t_irq
    LDI R7, >msg_t_irq
    CALL puts
    LDI R6, <msg_t_all
    LDI R7, >msg_t_all
    CALL puts
    JMP mon_loop

test_fail:
    CLI
    LDI R0, 0xA0
    ST [IRQ_HOOK], R0
    LDI R0, 0x00
    ST [0x4005], R0
    ST [0x4006], R0
    LDSP STACK_TOP
    SEI
    LDI R6, <msg_t_fail
    LDI R7, >msg_t_fail
    CALL puts
    JMP mon_loop

test_outer:
    PUSH R4
    LDI R4, 0x03
    CALL test_inner
    ADD R0, R4
    POP R4
    RET

test_inner:
    LDI R5, 0x10
    ADD R0, R5
    RET

test_irq_isr:
    PUSH R0
    LDI R0, 0xA5
    ST [0x4101], R0
    LDI R0, 0x00
    CMPI R0, 0x00
    POP R0
    IRET

cmd_dump:
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err
    ST [MON_ADDR_LO], R2
    ST [MON_ADDR_HI], R3

    CALL skip_spaces
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ dump_def_len
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err
    CMPI R2, 0
    JNZ dump_set_len
dump_def_len:
    LDI R2, 0x40
dump_set_len:
    ST [MON_CNT], R2

dump_line:
    LD R0, [MON_CNT]
    CMPI R0, 0
    JZ mon_loop

    MOV R4, R0
    CMPI R4, 16
    JBE dump_have_n
    LDI R4, 16
dump_have_n:
    SUB R0, R4
    ST [MON_CNT], R0

    LD R6, [MON_ADDR_LO]
    LD R7, [MON_ADDR_HI]

    MOV R2, R6
    MOV R3, R7
    CALL puthex16
    LDI R0, ':'
    CALL putc
    LDI R0, ' '
    CALL putc

    PUSH R6
    PUSH R7
    MOV R5, R4
dump_hex_loop:
    CMPI R5, 0
    JZ dump_pad_start
    LDP R1, [R6:R7]
    CALL puthex8
    LDI R0, ' '
    CALL putc
    CALL inc_hl
    DEC R5
    JMP dump_hex_loop

dump_pad_start:
    LDI R5, 16
    SUB R5, R4
dump_pad_loop:
    CMPI R5, 0
    JZ dump_ascii_start
    LDI R0, ' '
    CALL putc
    CALL putc
    CALL putc
    DEC R5
    JMP dump_pad_loop

dump_ascii_start:
    LDI R0, ' '
    CALL putc
    POP R7
    POP R6
    MOV R5, R4
dump_ascii_loop:
    CMPI R5, 0
    JZ dump_line_end
    LDP R0, [R6:R7]
    CMPI R0, 0x20
    JB dump_dot
    CMPI R0, 0x7E
    JA dump_dot
    JMP dump_emit_ch
dump_dot:
    LDI R0, '.'
dump_emit_ch:
    CALL putc
    CALL inc_hl
    DEC R5
    JMP dump_ascii_loop

dump_line_end:
    LDI R0, '\n'
    CALL putc
    ST [MON_ADDR_LO], R6
    ST [MON_ADDR_HI], R7
    JMP dump_line

cmd_write:
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err
    ST [MON_ADDR_LO], R2
    ST [MON_ADDR_HI], R3
    LDI R4, 0

write_loop:
    CALL skip_spaces
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ write_done
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err

    PUSH R6
    PUSH R7
    LD R6, [MON_ADDR_LO]
    LD R7, [MON_ADDR_HI]
    STP [R6:R7], R2
    CALL inc_hl
    ST [MON_ADDR_LO], R6
    ST [MON_ADDR_HI], R7
    POP R7
    POP R6
    INC R4
    JMP write_loop

write_done:
    CMPI R4, 0
    JZ cmd_err
    LDI R6, <msg_ok
    LDI R7, >msg_ok
    CALL puts
    JMP mon_loop

cmd_load:
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err
    ST [MON_ADDR_LO], R2
    ST [MON_ADDR_HI], R3
    LDI R0, 0
    ST [MON_TOT_LO], R0
    ST [MON_TOT_HI], R0

    LDI R6, <msg_load
    LDI R7, >msg_load
    CALL puts

load_line:
    LDI R6, <LINE_BUF
    LDI R7, >LINE_BUF
    LDI R1, LINE_MAX
    CALL gets

    LDI R6, <LINE_BUF
    LDI R7, >LINE_BUF
    CALL skip_spaces
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ load_done
    CMPI R0, '.'
    JZ load_done

load_byte:
    CALL skip_spaces
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ load_line
    CALL parse_hex16
    CMPI R0, 0
    JZ load_err

    PUSH R6
    PUSH R7
    LD R6, [MON_ADDR_LO]
    LD R7, [MON_ADDR_HI]
    STP [R6:R7], R2
    CALL inc_hl
    ST [MON_ADDR_LO], R6
    ST [MON_ADDR_HI], R7
    POP R7
    POP R6

    LD R0, [MON_TOT_LO]
    ADDI R0, 1
    ST [MON_TOT_LO], R0
    JNC load_byte
    LD R0, [MON_TOT_HI]
    ADDI R0, 1
    ST [MON_TOT_HI], R0
    JMP load_byte

load_err:
    LDI R6, <msg_err
    LDI R7, >msg_err
    CALL puts
    JMP load_line

load_done:
    LDI R6, <msg_loaded
    LDI R7, >msg_loaded
    CALL puts
    LD R2, [MON_TOT_LO]
    LD R3, [MON_TOT_HI]
    CALL puthex16
    LDI R6, <msg_bytes
    LDI R7, >msg_bytes
    CALL puts
    JMP mon_loop

cmd_go:
    CALL parse_hex16
    CMPI R0, 0
    JZ cmd_err
    MOV R6, R2
    MOV R7, R3
    CALL call_hl
    LDI R0, '\n'
    CALL putc
    JMP mon_loop

cmd_err:
    LDI R6, <msg_err
    LDI R7, >msg_err
    CALL puts
    JMP mon_loop

swi_entry:
    ST [SYS_HL_LO], R6
    ST [SYS_HL_HI], R7
    PUSH R2
    PUSH R3
    PUSH R4
    PUSH R5
    PUSH R6
    PUSH R7

    CMPI R0, NUM_SYSCALLS
    JAE swi_ret

    MOV R2, R0
    SHL R2
    LDI R6, <swi_table
    LDI R7, >swi_table
    ADD R6, R2
    JNC swi_no_carry
    INC R7
swi_no_carry:
    LDX R2, [R6:R7+0]
    LDX R3, [R6:R7+1]
    MOV R6, R2
    MOV R7, R3
    CALL call_hl

swi_ret:
    POP R7
    POP R6
    POP R5
    POP R4
    POP R3
    POP R2
    IRET

swi_table:
    .word sys_exit
    .word sys_putc
    .word sys_getc
    .word sys_puts
    .word sys_gets
    .word sys_puthex

sys_exit:
    LDSP STACK_TOP
    SEI
    JMP mon_loop

sys_putc:
    MOV R0, R1
    CALL putc
    RET

sys_getc:
    CALL getc
    RET

sys_puts:
    LD R6, [SYS_HL_LO]
    LD R7, [SYS_HL_HI]
    CALL puts
    RET

sys_gets:
    LD R6, [SYS_HL_LO]
    LD R7, [SYS_HL_HI]
    CALL gets
    RET

sys_puthex:
    CALL puthex8
    RET

call_hl:
    JMP_HL

inc_hl:
    ADDI R6, 1
    JNC inc_hl_done
    INC R7
inc_hl_done:
    RET

skip_spaces:
    LDP R0, [R6:R7]
    CMPI R0, ' '
    JNZ skip_done
    CALL inc_hl
    JMP skip_spaces
skip_done:
    RET

parse_hex16:
    CALL skip_spaces
    LDI R2, 0
    LDI R3, 0
    LDI R5, 0

ph_loop:
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ ph_end
    CMPI R0, ' '
    JZ ph_end

    CMPI R0, '0'
    JB ph_fail
    CMPI R0, '9'
    JBE ph_digit_09
    CMPI R0, 'A'
    JB ph_fail
    CMPI R0, 'F'
    JBE ph_digit_AF
    CMPI R0, 'a'
    JB ph_fail
    CMPI R0, 'f'
    JBE ph_digit_af
    JMP ph_fail

ph_digit_09:
    SUBI R0, '0'
    JMP ph_shift
ph_digit_AF:
    SUBI R0, 0x37
    JMP ph_shift
ph_digit_af:
    SUBI R0, 0x57

ph_shift:
    SHL R2
    RCL R3
    SHL R2
    RCL R3
    SHL R2
    RCL R3
    SHL R2
    RCL R3
    OR R2, R0

    INC R5
    CMPI R5, 4
    JA ph_fail
    CALL inc_hl
    JMP ph_loop

ph_end:
    CMPI R5, 0
    JZ ph_fail
    LDI R0, 1
    RET

ph_fail:
    LDI R0, 0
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

getc:
    PUSH R1
getc_wait:
    LD R1, [CON_STATUS]
    ANDI R1, 0x01
    JZ getc_wait
    LD R0, [CON_RX]
    POP R1
    RET

puts:
    PUSH R0
puts_loop:
    LDP R0, [R6:R7]
    CMPI R0, 0
    JZ puts_done
    CALL putc
    CALL inc_hl
    JMP puts_loop
puts_done:
    POP R0
    RET

gets:
    PUSH R2
    PUSH R3
    MOV R2, R1
    LDI R3, 0

gets_loop:
    CALL getc
    CMPI R0, '\r'
    JZ gets_enter
    CMPI R0, '\n'
    JZ gets_enter
    CMPI R0, 0x08
    JZ gets_bs
    CMPI R0, 0x7F
    JZ gets_bs

    CMPI R0, 0x20
    JB gets_loop
    CMPI R0, 0x7E
    JA gets_loop
    CMP R3, R2
    JAE gets_loop

    STP [R6:R7], R0
    CALL putc
    CALL inc_hl
    INC R3
    JMP gets_loop

gets_bs:
    CMPI R3, 0
    JZ gets_loop
    DEC R3
    CMPI R6, 0
    JNZ gets_bs_dec
    DEC R7
gets_bs_dec:
    DEC R6
    LDI R0, 0x08
    CALL putc
    LDI R0, ' '
    CALL putc
    LDI R0, 0x08
    CALL putc
    JMP gets_loop

gets_enter:
    LDI R0, 0
    STP [R6:R7], R0
    LDI R0, '\n'
    CALL putc
    MOV R0, R3
    POP R3
    POP R2
    RET

puthex16:
    PUSH R1
    MOV R1, R3
    CALL puthex8
    MOV R1, R2
    CALL puthex8
    POP R1
    RET

puthex8:
    PUSH R0
    PUSH R1
    MOV R0, R1
    SHR R0
    SHR R0
    SHR R0
    SHR R0
    CALL puthex_nib
    MOV R0, R1
    ANDI R0, 0x0F
    CALL puthex_nib
    POP R1
    POP R0
    RET

puthex_nib:
    CMPI R0, 10
    JB phn_09
    ADDI R0, 0x37
    JMP putc
phn_09:
    ADDI R0, '0'
    JMP putc

msg_banner:
    .asciiz "ZENITH MONITOR v1\nType 'h' for help.\n"
msg_prompt:
    .asciiz "ZENITH> "
msg_help:
    .asciiz "Commands:\n  h              help\n  d <addr> [n]   dump memory\n  w <addr> <b..> write hex bytes\n  l <addr>       load hex lines ('.' ends)\n  g <addr>       run at address\n  test           run self-test suite\n  c              clear screen\n"
msg_ok:
    .asciiz "OK\n"
msg_err:
    .asciiz "?\n"
msg_load:
    .asciiz "LOAD HEX ('.' OR BLANK TO END)\n"
msg_loaded:
    .asciiz "LOADED "
msg_bytes:
    .asciiz " BYTES\n"
msg_t_alu:
    .asciiz "ALU Test: Pass\n"
msg_t_branch:
    .asciiz "Branch Test: Pass\n"
msg_t_mem:
    .asciiz "Memory Test: Pass\n"
msg_t_stack:
    .asciiz "Stack Test: Pass\n"
msg_t_addr:
    .asciiz "Addressing Test: Pass\n"
msg_t_flags:
    .asciiz "Flags Test: Pass\n"
msg_t_swi:
    .asciiz "SWI Test: Pass\n"
msg_t_pulse:
    .asciiz "Pulse IRQ...\n"
msg_t_irq:
    .asciiz "IRQ Test: Pass\n"
msg_t_all:
    .asciiz "All Tests: Pass\n"
msg_t_fail:
    .asciiz "Fail\n"

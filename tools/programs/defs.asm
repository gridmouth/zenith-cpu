.equ CON_TX,       0xFE00
.equ CON_STATUS,   0xFE01
.equ CON_RX,       0xFE02
.equ CON_CTRL,     0xFE03

.equ IRQ_HOOK,     0x4004
.equ SYS_HL_LO,    0x4008
.equ SYS_HL_HI,    0x4009
.equ MON_ADDR_LO,  0x400A
.equ MON_ADDR_HI,  0x400B
.equ MON_CNT,      0x400C
.equ MON_TMP,      0x400D
.equ MON_TOT_LO,   0x400E
.equ MON_TOT_HI,   0x400F
.equ LINE_BUF,     0x4010
.equ LINE_MAX,     63

.equ USER_RAM,     0x4100
.equ STACK_TOP,    0xFE00

.equ SYS_EXIT,     0
.equ SYS_PUTC,     1
.equ SYS_GETC,     2
.equ SYS_PUTS,     3
.equ SYS_GETS,     4
.equ SYS_PUTHEX,   5
.equ NUM_SYSCALLS, 6

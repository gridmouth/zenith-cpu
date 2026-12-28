.org 0x0000

start:
    LDSP 0xFE00

    CALL test_memset
    CALL test_mul8
    CALL test_div8
    HLT

test_memset:
    LDI R6, 0x00
    LDI R7, 0x41
    LDI R0, 0xAA
    LDI R1, 0x05
    CALL memset

    LDI R6, 0x10
    LDI R7, 0x41
    LDI R0, 0x55
    LDI R1, 0x00
    CALL memset

    LDI R6, 0xFE
    LDI R7, 0x41
    LDI R0, 0xCC
    LDI R1, 0x04
    CALL memset

    RET

test_mul8:
    LDI R0, 0x00
    LDI R1, 0xFF
    CALL mul8
    ST [0x4120], R0
    ST [0x4121], R1
    
    LDI R0, 0x06
    LDI R1, 0x07
    CALL mul8
    ST [0x4122], R0
    ST [0x4123], R1

    LDI R0, 0x10
    LDI R1, 0x10
    CALL mul8
    ST [0x4124], R0
    ST [0x4125], R1

    LDI R0, 0xFF
    LDI R1, 0xFF
    CALL mul8
    ST [0x4126], R0
    ST [0x4127], R1

    RET

test_div8:
    LDI R0, 0x00
    LDI R1, 0x05
    CALL div8
    ST [0x4130], R0
    ST [0x4131], R1

    LDI R0, 0x07
    LDI R1, 0x0A
    CALL div8
    ST [0x4132], R0
    ST [0x4133], R1

    LDI R0, 0x64
    LDI R1, 0x0A
    CALL div8
    ST [0x4134], R0
    ST [0x4135], R1

    LDI R0, 0xFF
    LDI R1, 0x10
    CALL div8
    ST [0x4136], R0
    ST [0x4137], R1

    LDI R0, 0x2A
    LDI R1, 0x00
    CALL div8
    ST [0x4138], R0
    ST [0x4139], R1

    RET


.include "../lib/mem.asm"
.include "../lib/math.asm"
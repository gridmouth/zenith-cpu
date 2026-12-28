memset:
    CMPI R1, 0x00
    JZ memset_done
    
    STP [R6:R7], R0
    ADDI R6, 1
    JNC memset_no_carry

    INC R7

memset_no_carry:
    DEC R1
    JMP memset

memset_done:
    RET
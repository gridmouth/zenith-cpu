; #region mul8
mul8:
    PUSH R4
    PUSH R5

    MOV R4, R0
    LDI R5, 0x00
    LDI R2, 0x00
    LDI R3, 0x00

mul8_loop:
    CMPI R1, 0x00
    JZ mul8_done

    SHR R1
    JNC mul8_skip_add

    ADD R2, R4
    ADC R3, R5

mul8_skip_add:
    SHL R4
    RCL R5
    JMP mul8_loop

mul8_done:
    MOV R0, R2
    MOV R1, R3 
    POP R5
    POP R4
    RET
; #endregion

; #region div8
div8:
    CMPI R1, 0x00
    JZ div8_zero

    LDI R2, 0x00
    LDI R3, 0x08

div8_loop:
    SHL R0
    RCL R2
    CMP R2, R1
    JNC div8_next

    SUB R2, R1
    ORI R0, 0x01

div8_next:
    SUBI R3, 0x01
    JNZ div8_loop
    
    MOV R1, R2  
    RET

div8_zero:
    LDI R0, 0xFF
    LDI R1, 0xFF
    RET
; #endregion
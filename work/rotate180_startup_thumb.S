.syntax unified
.thumb
.cpu cortex-m33
.section .text.boot_draw_180,"ax",%progbits
.global boot_draw_180
.type boot_draw_180,%function
.thumb_func
boot_draw_180:
    /* Match the frame expected by the original submission and error paths. */
    push.w  {r4-r11, lr}
    sub     sp, #12
    mov     r7, sp
    mov     r4, r0
    ldr     r5, [r4]
    ldrb.w  r0, [r5, #27]
    cmp     r0, #16
    beq     .Lformat16
    cmp     r0, #32
    bne.w   .Lunsupported_format
    movs    r6, #2
    b       .Lgeometry
.Lformat16:
    movs    r6, #1

.Lgeometry:
    /* N65 v4's sole caller passes the centered 120 by 120 MiUI logo. */
    ldrh    r0, [r4, #8]
    cmp     r0, #135
    bne     .Lsubmit
    ldrh    r1, [r4, #10]
    cmp     r1, #165
    bne     .Lsubmit
    ldrh    r2, [r4, #12]
    cmp     r2, #255
    bne     .Lsubmit
    ldrh    r2, [r4, #14]
    movw    r3, #285
    cmp     r2, r3
    bne     .Lsubmit
    ldrh.w  r10, [r5, #10]
    cmp.w   r10, #255
    blo     .Lsubmit
    ldr     r2, [r5, #4]
    ldr     r3, [r4, #4]
    cmp     r2, #0
    beq     .Lsubmit
    cmp     r3, #0
    beq     .Lsubmit

    /* Source starts at the end of the stock input slice for its pixel depth.
       The destination advances by the original plane's stride each row. */
    mla     r0, r10, r1, r0
    lsl.w   r0, r0, r6
    add     r2, r0
    lsl.w   r10, r10, r6
    movw    r0, #14400
    lsl.w   r0, r0, r6
    add     r3, r0
    movs    r5, #120
    cmp     r6, #1
    beq     .Lrows16

.Lrows32:
    mov     r0, r2
    movs    r1, #120
.Lpixels32:
    ldr.w   r6, [r3, #-4]!
    str.w   r6, [r0], #4
    subs    r1, #1
    bne     .Lpixels32
    add     r2, r10
    subs    r5, #1
    bne     .Lrows32
    b       .Lsubmit

.Lrows16:
    mov     r0, r2
    movs    r1, #120
.Lpixels16:
    ldrh.w  r6, [r3, #-2]!
    strh.w  r6, [r0], #2
    subs    r1, #1
    bne     .Lpixels16
    add     r2, r10
    subs    r5, #1
    bne     .Lrows16
    b       .Lsubmit

/* Relative offsets from the entry at 0x25ab7c. These placeholders are excluded
   from the replacement. Their original firmware targets stay in place. */
.org 0x10e
.Lsubmit:
.org 0x12e
.Lunsupported_format:
.size boot_draw_180, .-boot_draw_180

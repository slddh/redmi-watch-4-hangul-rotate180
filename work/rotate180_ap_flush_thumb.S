.syntax unified
.thumb
.cpu cortex-m33
.section .text.n65_rotate_flush,"ax",%progbits
.global n65_rotate_flush
.type n65_rotate_flush,%function
.thumb_func
n65_rotate_flush:
    /* r0 = driver, r1 = submitted area, r2 = submitted pixel buffer. */
    ldrb    r3, [r0, #0x10]
    and.w   r3, r3, #0x37
    cmp     r3, #0x23                 /* 180 degrees, full refresh, direct */
    bne     .Lstock

    push    {r0-r2, r4}
    cbz     r2, .Ldiscard
    ldr     r3, [r0, #0x0c]           /* draw buffer descriptor */
    ldr     r4, [r3, #0x14]           /* last flush of this refresh */
    cbz     r4, .Ldiscard
    ldr     r4, [r1]
    cbnz    r4, .Ldiscard             /* area must start at (0, 0) */
    ldr     r4, [r0]                  /* packed 16-bit width and height */
    sub.w   r4, r4, #0x10000
    subs    r4, #1
    ldr     r1, [r1, #4]
    cmp     r1, r4
    bne     .Ldiscard
    ldrh    r4, [r0]
    ldrh    r1, [r0, #2]
    muls    r4, r1, r4
    ldr     r3, [r3, #0x0c]           /* capacity in LVGL 32-bit pixels */
    cmp     r4, r3
    bhi     .Ldiscard
    ldr     r3, [r0, #0x70]
    ldr.w   r3, [r3, #0x98]           /* fbdev bank about to be submitted */
    cmp     r2, r3
    bne     .Ldiscard
    lsls    r3, r2, #30
    bne     .Ldiscard                 /* 32-bit pixel alignment */

    add.w   r4, r2, r4, lsl #2
.Lnext:
    subs    r4, #4
    cmp     r2, r4
    bhs     .Lpass
    ldr     r1, [r2]
    ldr     r3, [r4]
    stmia   r2!, {r3}
    str     r1, [r4]
    b       .Lnext

.Lpass:
    pop     {r0-r2, r4}
.Lstock:
    push.w  {r4-r11, lr}               /* relocated fbdev_flush prologue */
    b       .Lresume
.Ldiscard:
    pop     {r0-r2, r4}
    b       .Lready

/* The builder replaces these placeholders with branches to the firmware. */
.org 96
.Lresume:
    nop.w
.Lready:
    nop.w
.size n65_rotate_flush, .-n65_rotate_flush

.syntax unified
.thumb
.cpu cortex-m33
.section .text.n65_install_rounder,"ax",%progbits
.global n65_install_rounder
.type n65_install_rounder,%function
.thumb_func
n65_install_rounder:
    /* r4 is the fbdev object, with its LVGL driver at offset 0x1c.
       r3 is the flag byte loaded by the original initialization. */
    bic.w   r3, r3, #0x77
    orr.w   r3, r3, #0x25
    strb.w  r3, [r4, #0x2c]
    adr.w   r12, .Lrounder
    orr.w   r12, r12, #1
    str.w   r12, [r4, #0x34]
    bx      lr

/* The separately compiled static callback begins at this offset. */
.org 32
.Lrounder:
.size n65_install_rounder, .-n65_install_rounder

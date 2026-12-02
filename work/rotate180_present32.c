#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Framebuffer view. Stride and capacity are in pixels of the caller's format. */
struct frame_view {
    void *pixels;
    uint32_t stride;
    uint32_t capacity;
};

static inline __attribute__((always_inline)) bool frame_span(
    struct frame_view view, uint32_t width, uint32_t height,
    uint32_t pixel_bytes, uintptr_t *byte_span)
{
    const uint32_t alignment = pixel_bytes == 3 ? 1 : pixel_bytes;
    if (view.pixels == NULL || view.stride < width || view.capacity < width ||
        (uintptr_t)view.pixels % alignment != 0) {
        return false;
    }
    if (height - 1 > (view.capacity - width) / view.stride) {
        return false;
    }
    uint32_t occupied = (height - 1) * view.stride + width;
    if (occupied > UINTPTR_MAX / pixel_bytes) {
        return false;
    }
    *byte_span = (uintptr_t)occupied * pixel_bytes;
    return (uintptr_t)view.pixels <= UINTPTR_MAX - *byte_span;
}

/*
 * Copy a complete logical frame to a separate output buffer at 180 degrees.
 * A complete copy also refreshes a physical buffer being reused after a swap.
 * The driver must own the destination until the copy and transfer complete.
 * This routine changes neither the logical frame nor padding between rows.
 */
static inline __attribute__((always_inline)) bool present(
    const struct frame_view *logical, const struct frame_view *physical,
    uint32_t width, uint32_t height, uint32_t pixel_bytes)
{
    if (logical == NULL || physical == NULL || width == 0 || height == 0) {
        return false;
    }

    struct frame_view source = *logical;
    struct frame_view destination = *physical;
    uintptr_t source_span, destination_span;
    if (!frame_span(source, width, height, pixel_bytes, &source_span) ||
        !frame_span(destination, width, height, pixel_bytes, &destination_span)) {
        return false;
    }

    uintptr_t from = (uintptr_t)source.pixels;
    uintptr_t to = (uintptr_t)destination.pixels;
    if (from < to + destination_span && to < from + source_span) {
        return false;
    }

    for (uint32_t y = 0; y < height; y++) {
        const uint8_t *src_row = (const uint8_t *)source.pixels +
                                 (size_t)y * source.stride * pixel_bytes;
        uint8_t *dst_row = (uint8_t *)destination.pixels +
                           (size_t)(height - 1 - y) * destination.stride * pixel_bytes;
        for (uint32_t x = 0; x < width; x++) {
            const uint8_t *pixel = src_row + (size_t)x * pixel_bytes;
            uint8_t *target = dst_row + (size_t)(width - 1 - x) * pixel_bytes;
            if (pixel_bytes == 4) {
                *(uint32_t *)target = *(const uint32_t *)pixel;
            } else if (pixel_bytes == 2) {
                *(uint16_t *)target = *(const uint16_t *)pixel;
            } else {
                target[0] = pixel[0];
                target[1] = pixel[1];
                target[2] = pixel[2];
            }
        }
    }
    return true;
}

bool rotate180_present16(const struct frame_view *logical,
                         const struct frame_view *physical,
                         uint32_t width, uint32_t height)
{
    return present(logical, physical, width, height, 2);
}

bool rotate180_present24(const struct frame_view *logical,
                         const struct frame_view *physical,
                         uint32_t width, uint32_t height)
{
    return present(logical, physical, width, height, 3);
}

bool rotate180_present32(const struct frame_view *logical,
                         const struct frame_view *physical,
                         uint32_t width, uint32_t height)
{
    return present(logical, physical, width, height, 4);
}

struct scanout_slot {
    struct frame_view view;
    uint32_t first_line;
    uint32_t last_ticket;
    uint32_t active_ticket;
};

struct scanout_request {
    uint16_t x;
    uint16_t y;
    uint16_t width;
    uint16_t height;
    uint32_t ticket;
};

/*
 * Reserve a 32-bit scanout bank, then generate a complete physical update.
 * The backend serializes access to each slot and releases a ticket only once
 * no in-flight update or pan can read this bank again.
 */
bool rotate180_prepare_scanout32(struct scanout_slot *slot,
                                 const struct frame_view *logical,
                                 uint32_t width, uint32_t height,
                                 struct scanout_request *request)
{
    if (slot == NULL || request == NULL ||
        slot->active_ticket != 0 || slot->last_ticket == UINT32_MAX ||
        width == 0 || width > UINT16_MAX ||
        height == 0 || height > UINT16_MAX ||
        slot->first_line > (uint32_t)UINT16_MAX - (height - 1)) {
        return false;
    }
    if (!present(logical, &slot->view, width, height, 4)) {
        return false;
    }

    uint32_t ticket = slot->last_ticket + 1;
    slot->last_ticket = ticket;
    slot->active_ticket = ticket;
    request->x = 0;
    request->y = (uint16_t)slot->first_line;
    request->width = (uint16_t)width;
    request->height = (uint16_t)height;
    request->ticket = ticket;
    return true;
}

bool rotate180_release_scanout(struct scanout_slot *slot, uint32_t completed_ticket)
{
    if (slot == NULL || completed_ticket == 0 || slot->active_ticket != completed_ticket) {
        return false;
    }
    slot->active_ticket = 0;
    return true;
}

struct lvgl_display_flags {
    int16_t width;
    int16_t height;
    uint8_t reserved[12];
    uint8_t flags;
};

struct lvgl_area {
    int16_t x1;
    int16_t y1;
    int16_t x2;
    int16_t y2;
};

/* Experimental invalidation callback for the verified N65 LVGL ABI.
 * Enlarge damage in direct, non-full-refresh software 180-degree mode only.
 */
void rotate180_full_frame_rounder(const struct lvgl_display_flags *display,
                                 struct lvgl_area *area)
{
    const uint8_t pipeline_bits = 0x37;
    const uint8_t direct_software_180 = 0x25;
    if ((display->flags & pipeline_bits) != direct_software_180 ||
        display->width <= 0 || display->height <= 0) {
        return;
    }

    area->x1 = 0;
    area->y1 = 0;
    area->x2 = display->width - 1;
    area->y2 = display->height - 1;
}

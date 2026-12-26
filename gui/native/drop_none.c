// Linux: the toolkit owns the Wayland and X11 connections, so nothing can be dropped yet.
#include "drop.h"

int32_t pck_drop_prepare(void) { return 0; }
int32_t pck_drop_attach(uint64_t host) { (void)host; return 0; }
int32_t pck_drop_hovering(void) { return 0; }
uint64_t pck_drop_take(uint8_t *out, uint64_t cap) { (void)out, (void)cap; return 0; }
int32_t pck_drop_fake(const uint8_t *path, uint64_t len, int32_t opened) { (void)path, (void)len, (void)opened; return 0; }

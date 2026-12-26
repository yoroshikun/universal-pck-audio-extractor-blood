// Files dropped on the window, or opened with the program from the file manager. The toolkit has no
// hook for either. All of this is for the window's own thread.
#pragma once
#include <stdint.h>

// Call before the window opens, so that files opened at launch aren't missed. 1 if it worked.
int32_t pck_drop_prepare(void);
// Lets files be dropped on this program's window. `host` is the toolkit's handle of it, and is woken
// when files arrive. 1 if it worked.
int32_t pck_drop_attach(uint64_t host);
// 1 while files are held over the window.
int32_t pck_drop_hovering(void);
// Moves the oldest path that arrived to `out`, as UTF-8. The answer is its length: 0 if there is none.
// A path longer than `cap` is dropped.
uint64_t pck_drop_take(uint8_t *out, uint64_t cap);
// For tests: goes through what a real drop of the one file does, from the system's callback on.
int32_t pck_drop_fake(const uint8_t *path, uint64_t len, int32_t opened);

// The toolkit's: queues an event for a window, waking its loop.
uint64_t blood_ui_post_event(uint64_t host, uint64_t kind, uint64_t mods, int64_t a, int64_t b);

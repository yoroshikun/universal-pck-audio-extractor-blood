// Takes WM_DROPFILES before the toolkit's window procedure sees it.
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdlib.h>
#include <string.h>
#include "drop.h"

typedef struct Path {
    struct Path *next;
    int len;
    char text[];
} Path;

static Path *g_first, **g_last = &g_first;
static uint64_t g_host;

static void arrived(HDROP drop) {
    UINT n = DragQueryFileW(drop, 0xFFFFFFFFu, NULL, 0);
    for (UINT i = 0; i < n; i++) {
        UINT len = DragQueryFileW(drop, i, NULL, 0);
        wchar_t *w = malloc((len + 1) * sizeof *w);
        if (!w) continue;
        if (DragQueryFileW(drop, i, w, len + 1) == len) {
            int bytes = WideCharToMultiByte(CP_UTF8, 0, w, (int)len, NULL, 0, NULL, NULL);
            Path *p = bytes > 0 ? malloc(sizeof *p + (size_t)bytes) : NULL;
            if (p) {
                p->next = NULL;
                p->len = WideCharToMultiByte(CP_UTF8, 0, w, (int)len, p->text, bytes, NULL, NULL);
                *g_last = p;
                g_last = &p->next;
            }
        }
        free(w);
    }
    DragFinish(drop);
    if (g_host) blood_ui_post_event(g_host, 1u, 0u, 0, 0); // EV_TICK
}

static LRESULT CALLBACK on_message(HWND h, UINT m, WPARAM w, LPARAM l, UINT_PTR id, DWORD_PTR data) {
    (void)id, (void)data;
    if (m == WM_DROPFILES) {
        arrived((HDROP)w);
        return 0;
    }
    return DefSubclassProc(h, m, w, l);
}

static BOOL CALLBACK pick_window(HWND h, LPARAM out) {
    wchar_t name[64];
    if (GetClassNameW(h, name, 64) == 0 || wcscmp(name, L"BloodUiWindowClass") != 0) return TRUE;
    *(HWND *)out = h;
    return FALSE;
}

static HWND our_window(void) {
    HWND h = NULL;
    EnumThreadWindows(GetCurrentThreadId(), pick_window, (LPARAM)&h);
    return h;
}

int32_t pck_drop_prepare(void) { return 1; }

int32_t pck_drop_attach(uint64_t host) {
    g_host = host;
    HWND h = our_window();
    // The icon that tools/windows_app.ps1 puts into the released program.
    HANDLE icon = h ? LoadImageW(GetModuleHandleW(NULL), MAKEINTRESOURCEW(1), IMAGE_ICON, 0, 0, LR_DEFAULTSIZE | LR_SHARED) : NULL;
    if (icon) {
        SendMessageW(h, WM_SETICON, ICON_BIG, (LPARAM)icon);
        SendMessageW(h, WM_SETICON, ICON_SMALL, (LPARAM)icon);
    }
    if (!h || !SetWindowSubclass(h, on_message, 1, 0)) return 0;
    DragAcceptFiles(h, TRUE);
    return 1;
}

int32_t pck_drop_hovering(void) { return 0; }

uint64_t pck_drop_take(uint8_t *out, uint64_t cap) {
    while (g_first) {
        Path *p = g_first;
        g_first = p->next;
        if (!g_first) g_last = &g_first;
        uint64_t len = (uint64_t)p->len;
        bool fits = len > 0 && len <= cap;
        if (fits) memcpy(out, p->text, len);
        free(p);
        if (fits) return len;
    }
    return 0;
}

int32_t pck_drop_fake(const uint8_t *path, uint64_t len, int32_t opened) {
    HWND h = our_window();
    if (!h || opened || len > 32767) return 0;
    int n = MultiByteToWideChar(CP_UTF8, 0, (const char *)path, (int)len, NULL, 0);
    if (n <= 0) return 0;
    // Zeroed, which ends both the name and the list of names.
    HGLOBAL mem = GlobalAlloc(GHND, sizeof(DROPFILES) + ((size_t)n + 2) * sizeof(wchar_t));
    if (!mem) return 0;
    DROPFILES *d = GlobalLock(mem);
    d->pFiles = sizeof *d;
    d->fWide = TRUE;
    MultiByteToWideChar(CP_UTF8, 0, (const char *)path, (int)len, (wchar_t *)(d + 1), n);
    GlobalUnlock(mem);
    SendMessageW(h, WM_DROPFILES, (WPARAM)mem, 0); // `DragFinish` frees `mem`
    return 1;
}

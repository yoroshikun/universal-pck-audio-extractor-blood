// Adds the drag and "open with" messages to the toolkit's window and application delegates.
#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include "drop.h"

static NSMutableArray<NSString *> *g_paths;
static uint64_t g_host;
static bool g_hovering, g_attached;

static void wake(void) {
    if (g_host) blood_ui_post_event(g_host, 1u, 0u, 0, 0); // EV_TICK
}

static void arrived(NSArray<NSURL *> *urls) {
    if (!g_paths) g_paths = [NSMutableArray array];
    for (NSURL *u in urls) {
        if (u.isFileURL && u.path) [g_paths addObject:u.path];
    }
    wake();
}

static NSArray<NSURL *> *files_of(id<NSDraggingInfo> info) {
    return [info.draggingPasteboard readObjectsForClasses:@[ NSURL.class ]
                                                  options:@{NSPasteboardURLReadingFileURLsOnlyKey : @YES}];
}

static void hover(bool on) {
    if (g_hovering == on) return;
    g_hovering = on;
    wake();
}

static NSDragOperation drag_entered(id self, SEL cmd, id<NSDraggingInfo> info) {
    (void)self, (void)cmd;
    if (files_of(info).count == 0) return NSDragOperationNone;
    hover(true);
    return NSDragOperationCopy;
}
static NSDragOperation drag_updated(id self, SEL cmd, id<NSDraggingInfo> info) {
    (void)self, (void)cmd, (void)info;
    return g_hovering ? NSDragOperationCopy : NSDragOperationNone;
}
static void drag_exited(id self, SEL cmd, id info) {
    (void)self, (void)cmd, (void)info;
    hover(false);
}
static BOOL drag_prepare(id self, SEL cmd, id info) {
    (void)self, (void)cmd, (void)info;
    return YES;
}
static BOOL drag_perform(id self, SEL cmd, id<NSDraggingInfo> info) {
    (void)self, (void)cmd;
    NSArray<NSURL *> *urls = files_of(info);
    hover(false);
    arrived(urls);
    return urls.count > 0;
}
static void open_urls(id self, SEL cmd, NSApplication *app, NSArray<NSURL *> *urls) {
    (void)self, (void)cmd, (void)app;
    arrived(urls);
}

static bool add(Class c, SEL name, IMP f, const char *types) {
    return class_getInstanceMethod(c, name) != NULL || class_addMethod(c, name, f, types);
}

int32_t pck_drop_prepare(void) {
    Class app = objc_getClass("UiAppDelegate"), win = objc_getClass("UiWinDelegate");
    if (!app || !win) return 0;
    const char *op = @encode(NSDragOperation);
    char types[16];
    snprintf(types, sizeof types, "%s@:@", op);
    bool ok = add(app, @selector(application:openURLs:), (IMP)open_urls, "v@:@@");
    ok = add(win, @selector(draggingEntered:), (IMP)drag_entered, types) && ok;
    ok = add(win, @selector(draggingUpdated:), (IMP)drag_updated, types) && ok;
    ok = add(win, @selector(draggingExited:), (IMP)drag_exited, "v@:@") && ok;
    snprintf(types, sizeof types, "%s@:@", @encode(BOOL));
    ok = add(win, @selector(prepareForDragOperation:), (IMP)drag_prepare, types) && ok;
    ok = add(win, @selector(performDragOperation:), (IMP)drag_perform, types) && ok;
    return ok;
}

static NSWindow *our_window(void) {
    Class del = objc_getClass("UiWinDelegate");
    for (NSWindow *w in NSApp.windows) {
        if (del && [(id)w.delegate isKindOfClass:del]) return w;
    }
    return nil;
}

int32_t pck_drop_attach(uint64_t host) {
    g_host = host;
    NSWindow *w = our_window();
    if (!w) return 0;
    [w registerForDraggedTypes:@[ NSPasteboardTypeFileURL ]];
    g_attached = true;
    return 1;
}

int32_t pck_drop_hovering(void) { return g_hovering; }

uint64_t pck_drop_take(uint8_t *out, uint64_t cap) {
    while (g_paths.count > 0) {
        NSData *d = [g_paths[0] dataUsingEncoding:NSUTF8StringEncoding];
        [g_paths removeObjectAtIndex:0];
        if (d.length == 0 || d.length > cap) continue;
        memcpy(out, d.bytes, d.length);
        return d.length;
    }
    return 0;
}

// What AppKit hands a drag target, as far as the methods above look.
@interface PckFakeDrag : NSObject
@property(nonatomic, strong) NSPasteboard *draggingPasteboard;
@end
@implementation PckFakeDrag
@end

int32_t pck_drop_fake(const uint8_t *path, uint64_t len, int32_t opened) {
    @autoreleasepool {
        NSString *p = [[NSString alloc] initWithBytes:path length:len encoding:NSUTF8StringEncoding];
        if (!p) return 0;
        NSURL *url = [NSURL fileURLWithPath:p];
        if (opened) {
            id<NSApplicationDelegate> d = NSApp.delegate;
            if (![d respondsToSelector:@selector(application:openURLs:)]) return 0;
            [d application:NSApp openURLs:@[ url ]];
            return 1;
        }
        NSWindow *w = our_window();
        id<NSDraggingDestination> d = (id)w.delegate;
        if (!w || !g_attached) return 0;
        PckFakeDrag *drag = [PckFakeDrag new];
        drag.draggingPasteboard = [NSPasteboard pasteboardWithUniqueName];
        [drag.draggingPasteboard writeObjects:@[ url ]];
        id info = drag;
        bool ok = [d draggingEntered:info] == NSDragOperationCopy && g_hovering &&
                  [d draggingUpdated:info] == NSDragOperationCopy;
        [d draggingExited:info];
        ok = ok && !g_hovering && [d draggingEntered:info] == NSDragOperationCopy &&
             [d prepareForDragOperation:info] && [d performDragOperation:info] && !g_hovering;
        [drag.draggingPasteboard releaseGlobally];
        return ok;
    }
}

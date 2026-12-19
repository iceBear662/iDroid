// SPDX-License-Identifier: GPL-3.0-or-later
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <dlfcn.h>

// The snapshot service returns an opaque black IOSurface with a success status.
// Let MapKit render in the widget instead, keeping its camera, annotations,
// attribution, scale and traits. Copying the returned CGImage is already too late.
static BOOL useSnapshotService(id options, SEL cmd) { return NO; }

// WidgetKit backgrounds the extension while MapKit is drawing. Without this
// option the in-process request waits for foregrounding until the widget
// cancels it, leaving only its background color on the Home Screen.
static BOOL rendersInBackground(id options, SEL cmd) { return YES; }

__attribute__((constructor)) static void installMapWidget(void) {
  const char *name = getprogname();
  if (!name || strcmp(name, "GeneralMapsWidget")) return;
  dlopen("/System/Library/Frameworks/MapKit.framework/MapKit", RTLD_LAZY | RTLD_LOCAL);
  Class options = objc_lookUpClass("MKMapSnapshotOptions");
  Method service = class_getInstanceMethod(options, sel_registerName("_useSnapshotService"));
  Method background = class_getInstanceMethod(options, sel_registerName("_rendersInBackground"));
  const char *serviceEnc = service ? method_getTypeEncoding(service) : NULL;
  const char *backgroundEnc = background ? method_getTypeEncoding(background) : NULL;
  if (!serviceEnc || !backgroundEnc || strcmp(serviceEnc, "B16@0:8") ||
      strcmp(backgroundEnc, "B16@0:8")) return;
  method_setImplementation(background, (IMP)rendersInBackground);
  method_setImplementation(service, (IMP)useSnapshotService);
}

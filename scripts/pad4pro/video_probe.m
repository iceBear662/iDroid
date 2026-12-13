// SPDX-License-Identifier: GPL-3.0-or-later
// Guest only. Layout from tests/host/iosurfacetest.cpp, formats 500/505 from
// upstream #1310. Read six synthetic BT.601 texels with an upstream test shader.
#import <Foundation/Foundation.h>
#import <IOKit/IOKitLib.h>
#import <IOSurface/IOSurface.h>
#import <Metal/Metal.h>
#include <mach-o/getsect.h>
#include <mach-o/ldsyms.h>
#include <math.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>

static NSDictionary *plane(unsigned w, unsigned h, unsigned base, unsigned offset,
                           unsigned size, unsigned bpe, unsigned stride) {
    return @{@"IOSurfacePlaneWidth":@(w), @"IOSurfacePlaneHeight":@(h),
             @"IOSurfacePlaneBase":@(base), @"IOSurfacePlaneOffset":@(offset),
             @"IOSurfacePlaneSize":@(size), @"IOSurfacePlaneBytesPerElement":@(bpe),
             @"IOSurfacePlaneBytesPerRow":@(stride)};
}

// The bundled reims-vgpu read_texels shader writes half4. Only dispatch 24
// threads in row zero. Sample the interior of 8-pixel bars so chroma interpolation never crosses bars.
static bool paint(IOSurfaceRef s,int bits) {
    static const unsigned codes[3][3]={{81,90,240},{145,54,34},{41,240,110}};
    IOSurfaceSetValue(s,CFSTR("IOSurfaceYCbCrMatrix"),CFSTR("ITU_R_601_4"));
    if(IOSurfaceLock(s,0,NULL)!=0) return false;
    void *y=IOSurfaceGetBaseAddressOfPlane(s,0), *uv=IOSurfaceGetBaseAddressOfPlane(s,1);
    if(y && uv) for(unsigned i=0;i<24;i++) {
        unsigned luma=codes[i/8][0], chroma=codes[i/8][1+(i%2)];
        if(bits==8) {
            ((uint8_t *)y)[i]=luma;
            ((uint8_t *)uv)[i]=chroma;
        } else {
            ((uint16_t *)y)[i]=luma<<8;
            ((uint16_t *)uv)[i]=chroma<<8;
        }
    }
    return IOSurfaceUnlock(s,0,NULL)==0 && y && uv;
}

static bool readPixels(id<MTLDevice> gpu,id<MTLTexture> t,int bits,bool border) {
    unsigned long n=0;
    const uint8_t *blob=getsectiondata(&_mh_execute_header,"__DATA","__metallib",&n);
    if(!blob || !n) return false;
    id<MTLLibrary> lib=[gpu newLibraryWithData:dispatch_data_create(blob,n,NULL,
        DISPATCH_DATA_DESTRUCTOR_DEFAULT) error:NULL];
    id<MTLFunction> fn=[lib newFunctionWithName:@"read_texels"];
    if(!fn) { puts("PadVideo missing function"); return false; }
    id<MTLComputePipelineState> pipe=[gpu newComputePipelineStateWithFunction:fn error:NULL];
    id<MTLBuffer> buf=[gpu newBufferWithLength:256 options:MTLResourceStorageModeShared];
    id<MTLCommandQueue> queue=[gpu newCommandQueue];
    id<MTLCommandBuffer> cmd=[queue commandBuffer];
    if(!pipe || !buf.contents || !cmd) { puts("PadVideo setup failed"); return false; }
    memset(buf.contents,0xff,256);
    id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];
    [e setComputePipelineState:pipe];
    [e setTexture:t atIndex:0];
    [e setBuffer:buf offset:0 atIndex:0];
    [e dispatchThreadgroups:MTLSizeMake(1,1,1) threadsPerThreadgroup:MTLSizeMake(24,1,1)];
    [e endEncoding];
    [cmd commit];
    [cmd waitUntilCompleted];
    if(cmd.status!=MTLCommandBufferStatusCompleted) {
        printf("PadVideo command status=%lu\n",(unsigned long)cmd.status);
        return false;
    }
    const __fp16 *v=buf.contents;
    bool good=true;
    printf("PadVideo bits=%d border=%d RGB",bits,border);
    for(int i=0;i<6;i++) {
        for(int lane=0;lane<4;lane++) {
            int pos=(i/2)*8+3+i%2;
            float x=v[pos*4+lane], want=(lane==3 || lane==i/2)?1.0f:0.0f;
            if(!isfinite(x) || fabsf(x-want)>0.03f) good=false;
            if(!(i%2) && lane<3) printf(" %.3f",x);
        }
    }
    printf(" match=%d\n",good);
    return good;
}

static bool texture(id<MTLDevice> gpu, int bits, bool border) {
    unsigned w=border?3840:64, h=border?2160:64, b=bits==10?2:1;
    unsigned bytes=w*h*b;
    NSArray *planes=border ?
        @[plane(w,h,0x200,0x7c280,0x1151000,2,7936),
          plane(w/2,h/2,0x1151200,0x118f280,0x8a8800,4,7936)] :
        @[plane(w,h,0,0,bytes,b,w*b),plane(w/2,h/2,bytes,bytes,bytes/2,2*b,w*b)];
    NSDictionary *info=@{@"IOSurfaceWidth":@(w), @"IOSurfaceHeight":@(h),
        @"IOSurfacePixelFormat":@(bits==10?0x78343230:0x34323076),
        @"IOSurfaceAllocSize":@(border?0x19fae00:bytes+bytes/2),
        @"IOSurfaceBytesPerElement":@1, @"IOSurfaceBytesPerRow":@(border?12612:w*b),
        @"IOSurfacePlaneInfo":planes};
    IOSurfaceRef s=IOSurfaceCreate((__bridge CFDictionaryRef)info);
    bool layout=s && IOSurfaceGetPlaneCount(s)==2 &&
        IOSurfaceGetWidthOfPlane(s,0)==w && IOSurfaceGetHeightOfPlane(s,1)==h/2 &&
        IOSurfaceGetBytesPerRowOfPlane(s,0)==(border?7936:w*b);
    if (layout && border) {
        uintptr_t start=(uintptr_t)IOSurfaceGetBaseAddress(s);
        layout=start && (uintptr_t)IOSurfaceGetBaseAddressOfPlane(s,0)-start==0x7c280 &&
            (uintptr_t)IOSurfaceGetBaseAddressOfPlane(s,1)-start==0x118f280;
    }
    MTLPixelFormat fmt=(MTLPixelFormat)(bits==10?505:500);
    id<MTLTexture> t=nil;
    if (gpu && layout && paint(s,bits)) {
        MTLTextureDescriptor *d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:fmt
            width:w height:h mipmapped:NO];
        d.storageMode=MTLStorageModeShared;
        d.usage=MTLTextureUsageShaderRead;
        t=[gpu newTextureWithDescriptor:d iosurface:s plane:0];
    }
    bool ok=t && t.width==w && t.height==h && t.pixelFormat==fmt;
    printf("PadVideo bits=%d border=%d surface=%d layout=%d texture=%d\n",
           bits,border,s!=NULL,layout,ok);
    if (ok) ok=readPixels(gpu,t,bits,border);
    if (s) CFRelease(s);
    return ok;
}

int main(int argc,char **argv) {
    setbuf(stdout,NULL);
    if(argc!=2) return 2;
    if(!strcmp(argv[1],"desktop")) {
        // Only lower guest credentials, never change the Android identity.
        if(setgid(20)||setuid(501)||geteuid()!=501||getegid()!=20) return 3;
    } else if(strcmp(argv[1],"initial")) return 2;
    #define PLUGIN "/System/Library/Extensions/reims-graphics.bundle"
    printf("PadVideo role=%s bundle_search=%d plist_read=%d driver_read=%d driver_exec=%d\n",
           argv[1],access(PLUGIN,X_OK)==0,access(PLUGIN "/Contents/Info.plist",R_OK)==0,
           access(PLUGIN "/Contents/MacOS/reims-graphics",R_OK)==0,
           access(PLUGIN "/Contents/MacOS/reims-graphics",X_OK)==0);
    @autoreleasepool {
        io_service_t svc=IOServiceGetMatchingService(kIOMainPortDefault,IOServiceMatching("IOAcceleratorES"));
        printf("PadVideo role=%s accelerator=%d\n",argv[1],svc!=IO_OBJECT_NULL);
        if(svc) IOObjectRelease(svc);
        id<MTLDevice> gpu=MTLCreateSystemDefaultDevice();
        printf("PadVideo device=%d\n",gpu!=nil);
        bool a=texture(gpu,8,false);
        bool b=texture(gpu,10,false);
        bool c=texture(gpu,10,true);
        return a && b && c && svc ? 0 : 4;
    }
}

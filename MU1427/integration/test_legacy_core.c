/* SPDX-License-Identifier: GPL-3.0-or-later
 * Host-only double; native tests load the actual, unchanged legacy core binaries.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef int32_t Status;
void *CFStringCreateWithCString(void*,const char*,uint32_t);void *CFDictionaryCreateMutable(void*,long,const void*,const void*);
void CFDictionarySetValue(void*,const void*,const void*);Status CFDictionarySetInt64(void*,const void*,int64_t);
const void *CFDictionaryGetValue(const void*,const void*);void *CFArrayCreateMutableCopy(void*,long,const void*);
void CFArrayAppendValue(void*,const void*);void CFRelease(const void*);
extern int kCFLDictionaryKeyCallBacksCFLTypes,kCFLDictionaryValueCallBacksCFLTypes;
static void n(void*d,const char*k,int v){void*s=CFStringCreateWithCString(NULL,k,0x08000100U);CFDictionarySetInt64(d,s,v);CFRelease(s);}
void *AirPlayCopyServerInfo(void*s,const void*d,const void*i,Status*error){
 typedef void*(*Fn)(void*,const void*,const void*,Status*);Fn real=(Fn)dlsym(RTLD_NEXT,"AirPlayCopyServerInfo");
 void*info=real(s,d,i,error),*key,*display,*array;const char*mode=getenv("LEGACY_TEST_VARIANT");int x=200,y=96,w=400,h=364;
 if(mode&&!strcmp(mode,"no-card")){y=80;h=380;}if(mode&&!strcmp(mode,"wide-card")){x=160;w=480;}
 key=CFStringCreateWithCString(NULL,"displays",0x08000100U);array=CFArrayCreateMutableCopy(NULL,0,CFDictionaryGetValue(info,key));if(!array){CFRelease(key);return info;}
 display=CFDictionaryCreateMutable(NULL,0,&kCFLDictionaryKeyCallBacksCFLTypes,&kCFLDictionaryValueCallBacksCFLTypes);
 n(display,"type",111);n(display,"widthPixels",800);n(display,"heightPixels",480);n(display,"safeX",x);n(display,"safeY",y);n(display,"safeW",w);n(display,"safeH",h);
 CFArrayAppendValue(array,display);CFDictionarySetValue(info,key,array);CFRelease(display);CFRelease(array);CFRelease(key);return info;
}

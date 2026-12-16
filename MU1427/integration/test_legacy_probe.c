/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int32_t Status;
void *AirPlayCopyServerInfo(void*,const void*,const void*,Status*);
void *AirPlayReceiverServerPlatformCopyProperty(void*,uint32_t,const void*,const void*,Status*);
void *CFStringCreateWithCString(void*,const char*,uint32_t);void CFRelease(const void*);
const void*CFDictionaryGetValue(const void*,const void*);int64_t CFDictionaryGetInt64(const void*,const void*,Status*);
long CFArrayGetCount(const void*);const void*CFArrayGetValueAtIndex(const void*,long);
unsigned long CFGetTypeID(const void*);unsigned long CFArrayGetTypeID(void);
int legacy_test_args(void*,uint32_t,const void*,const void*,Status*);void legacy_test_reset(int,int,int,int);int legacy_test_live(void);int legacy_test_info_calls(void);void legacy_test_fail_string(void);
static const void*get(const void*d,const char*k){void*s=CFStringCreateWithCString(NULL,k,0x08000100U);const void*v=CFDictionaryGetValue(d,s);CFRelease(s);return v;}
static int64_t number(const void*d,const char*k){void*s=CFStringCreateWithCString(NULL,k,0x08000100U);Status e;int64_t n=CFDictionaryGetInt64(d,s,&e);CFRelease(s);assert(!e);return n;}
static void main_ok(const void*a){const void*d=CFArrayGetValueAtIndex(a,0);assert(number(d,"widthPixels")==1264&&number(d,"heightPixels")==640&&number(d,"widthPhysical")==206&&number(d,"heightPhysical")==104);}
static void cluster_ok(const void*a,const char*mode){const void*d,*area;int x=200,y=96,w=400,h=364;assert(CFArrayGetCount(a)==2);main_ok(a);d=CFArrayGetValueAtIndex(a,1);assert(number(d,"type")==111&&number(d,"widthPixels")==800&&number(d,"heightPixels")==480);
 if(!strcmp(mode,"no-card")){y=80;h=380;}if(!strcmp(mode,"wide-card")){x=160;w=480;}
#ifdef LEGACY_HOST_DOUBLE
 area=d;assert(number(area,"safeX")==x&&number(area,"safeY")==y&&number(area,"safeW")==w&&number(area,"safeH")==h);
#else
 area=CFArrayGetValueAtIndex(get(d,"viewAreas"),0);area=get(area,"safeArea");assert(number(area,"originXPixels")==x&&number(area,"originYPixels")==y&&number(area,"widthPixels")==w&&number(area,"heightPixels")==h);
#endif
}
int main(int argc,char**argv){
 static int server,qualifier;void *key,*result,*info;Status e;int cases=0;const char*mode=argc>1?argv[1]:"default";
 setenv("CARPLAY_ALTSCREEN_ENABLE","1",1);setenv("CARPLAY_ALTSCREEN_LOG","/dev/null",1);
 key=CFStringCreateWithCString(NULL,"displays",0x08000100U);
 unsetenv("CARPLAY_LEGACY_ADAPTER_ENABLE");legacy_test_reset(0,0,0,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,0x5a17,key,&qualifier,&e);assert(!e&&CFArrayGetCount(result)==1&&!legacy_test_info_calls());main_ok(result);CFRelease(result);cases++;
 setenv("CARPLAY_LEGACY_ADAPTER_ENABLE","1",1);
 legacy_test_reset(0,0,0,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,0x5a17,key,&qualifier,&e);assert(!e&&legacy_test_info_calls()==1&&legacy_test_args(&server,0x5a17,key,&qualifier,&e));cluster_ok(result,mode);CFRelease(result);cases++;
 legacy_test_reset(0,0,0,0);info=AirPlayCopyServerInfo(&server,NULL,NULL,&e);assert(!e&&legacy_test_info_calls()==1);cluster_ok(get(info,"displays"),mode);CFRelease(info);cases++;
 legacy_test_reset(0,0,0,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,NULL);cluster_ok(result,mode);CFRelease(result);cases++;
 legacy_test_reset(-17,0,0,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,&e);assert(e==-17&&CFArrayGetCount(result)==1&&!legacy_test_info_calls());CFRelease(result);cases++;
 legacy_test_reset(0,1,0,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,&e);assert(!e&&CFArrayGetCount(result)==2&&!legacy_test_info_calls());CFRelease(result);cases++;
 legacy_test_reset(0,0,1,0);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,&e);assert(CFGetTypeID(result)!=CFArrayGetTypeID()&&!legacy_test_info_calls());CFRelease(result);cases++;
 legacy_test_reset(0,0,0,2);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,&e);assert(!e&&CFArrayGetCount(result)==1);CFRelease(result);cases++;
 legacy_test_reset(0,0,0,0);legacy_test_fail_string();result=AirPlayReceiverServerPlatformCopyProperty(&server,7,key,&qualifier,&e);assert(!e&&CFArrayGetCount(result)==1&&!legacy_test_info_calls());CFRelease(result);cases++;
 legacy_test_reset(0,0,0,0);{void*other=CFStringCreateWithCString(NULL,"audioFormats",0x08000100U);result=AirPlayReceiverServerPlatformCopyProperty(&server,7,other,&qualifier,&e);assert(!e&&CFArrayGetCount(result)==1&&!legacy_test_info_calls());CFRelease(result);CFRelease(other);}cases++;
 CFRelease(key);assert(!legacy_test_live());printf("LEGACY_ADAPTER_PASS variant=%s cases=%d main_unchanged=1 recursion_guard=1 leaks=0\n",mode,cases);return 0;
}

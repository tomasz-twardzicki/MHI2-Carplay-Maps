/* SPDX-License-Identifier: GPL-3.0-or-later
 * MU1427 v1.2.0 companion. Preload before the UNCHANGED legacy core.
 * Geometry and transport remain owned by that core. No fixed code/data offsets.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
typedef int32_t Status;
typedef void *(*InfoFn)(void *,const void *,const void *,Status *);
typedef void *(*PropertyFn)(void *,uint32_t,const void *,const void *,Status *);
typedef unsigned long (*TypeFn)(const void *);
typedef unsigned long (*TypeIDFn)(void);
typedef unsigned char (*EqualFn)(const void *,const void *);
typedef void *(*StringFn)(void *,const char *,uint32_t);
typedef const void *(*GetFn)(const void *,const void *);
typedef int64_t (*IntFn)(const void *,const void *,Status *);
typedef long (*CountFn)(const void *);
typedef const void *(*AtFn)(const void *,long);
typedef void *(*CopyFn)(void *,long,const void *);
typedef void (*AppendFn)(void *,const void *);
typedef void (*ReleaseFn)(const void *);
static pthread_once_t once=PTHREAD_ONCE_INIT;
static pthread_key_t depth_key;
static int key_valid;
static void key_init(void){ key_valid=pthread_key_create(&depth_key,NULL)==0; }
static int opted_in(void){
 const char *a=getenv("CARPLAY_LEGACY_ADAPTER_ENABLE"),*b=getenv("CARPLAY_ALTSCREEN_ENABLE");
 return a&&!strcmp(a,"1")&&b&&b[0]&&strcmp(b,"0");
}
static void event(const char *text){
 const char *path=getenv("CARPLAY_ALTSCREEN_LOG");struct stat st;int fd;
 if(!path||!path[0])path="/ramdisk/carplaymaps-video.log";
 fd=open(path,O_WRONLY|O_CREAT|O_APPEND|O_NONBLOCK,0600);if(fd<0)return;
 if(!fstat(fd,&st)&&S_ISREG(st.st_mode)&&st.st_size<4*1024*1024){
  (void)write(fd,text,strlen(text));(void)write(fd,"\n",1);
 }
 close(fd);
}
static uintptr_t depth(void){
 if(pthread_once(&once,key_init)||!key_valid)return UINTPTR_MAX;
 return (uintptr_t)pthread_getspecific(depth_key);
}
static void *copy_info(void *server,const void *device,const void *iface,Status *error,int bootstrap){
 InfoFn real=(InfoFn)dlsym(RTLD_NEXT,"AirPlayCopyServerInfo");
 uintptr_t old=0;int entered=0;void *result;
 if(!real){if(error)*error=-1;return NULL;}
 if(opted_in()){
  old=depth();
  if(old!=UINTPTR_MAX&&old<UINTPTR_MAX-1)
   entered=pthread_setspecific(depth_key,(void *)(old+1))==0;
  if(bootstrap&&!entered){if(error)*error=-1;return NULL;}
 }
 result=real(server,device,iface,error);
 if(entered)(void)pthread_setspecific(depth_key,(void *)old);
 return result;
}
void *AirPlayCopyServerInfo(void *server,const void *device,const void *iface,Status *error){
 return copy_info(server,device,iface,error,0);
}
void *AirPlayReceiverServerPlatformCopyProperty(void *server,uint32_t flags,
 const void *property,const void *qualifier,Status *error){
 PropertyFn real=(PropertyFn)dlsym(RTLD_NEXT,"AirPlayReceiverServerPlatformCopyProperty");
 StringFn string=(StringFn)dlsym(RTLD_NEXT,"CFStringCreateWithCString");
 ReleaseFn release=(ReleaseFn)dlsym(RTLD_NEXT,"CFRelease");
 EqualFn equal=(EqualFn)dlsym(RTLD_NEXT,"CFEqual");
 TypeFn type=(TypeFn)dlsym(RTLD_NEXT,"CFGetTypeID");
 TypeIDFn array_type=(TypeIDFn)dlsym(RTLD_NEXT,"CFArrayGetTypeID");
 TypeIDFn dict_type=(TypeIDFn)dlsym(RTLD_NEXT,"CFDictionaryGetTypeID");
 CountFn count=(CountFn)dlsym(RTLD_NEXT,"CFArrayGetCount");
 AtFn at=(AtFn)dlsym(RTLD_NEXT,"CFArrayGetValueAtIndex");
 IntFn integer=(IntFn)dlsym(RTLD_NEXT,"CFDictionaryGetInt64");
 GetFn get=(GetFn)dlsym(RTLD_NEXT,"CFDictionaryGetValue");
 CopyFn copy=(CopyFn)dlsym(RTLD_NEXT,"CFArrayCreateMutableCopy");
 AppendFn append=(AppendFn)dlsym(RTLD_NEXT,"CFArrayAppendValue");
 void *result,*display_key=NULL,*type_key=NULL,*info=NULL,*replacement=NULL;
 const void *displays,*entry,*cluster=NULL;long i,n;Status status=0;
 if(!real){if(error)*error=-1;return NULL;}
 result=real(server,flags,property,qualifier,error);
 if(!opted_in()||!result||!property||(error&&*error)||depth()!=0)return result;
 if(!string||!release||!equal||!type||!array_type||!dict_type||!count||!at||!integer||!get||!copy||!append)return result;
 display_key=string(NULL,"displays",0x08000100U);
 if(!display_key||!equal(property,display_key)||type(result)!=array_type())goto done;
 n=count(result);if(n<1)goto done;
 type_key=string(NULL,"type",0x08000100U);if(!type_key)goto done;
 for(i=0;i<n;i++){
  entry=at(result,i);if(!entry||type(entry)!=dict_type())goto done;
  if(integer(entry,type_key,&status)==111&&!status)goto done;
 }
 /* A separate property query can precede /info. Ask the original legacy core
  * for its own descriptor. The per-thread guard prevents /info -> property ->
  * /info recursion and leaves the original /info path entirely in charge.
  */
 info=copy_info(server,NULL,NULL,&status,1);
 if(!info||status||type(info)!=dict_type())goto done;
 displays=get(info,display_key);if(!displays||type(displays)!=array_type())goto done;
 n=count(displays);
 for(i=0;i<n;i++){
  entry=at(displays,i);if(!entry||type(entry)!=dict_type())goto done;
  if(integer(entry,type_key,&status)==111&&!status){cluster=entry;break;}
 }
 if(!cluster){event("legacy-adapter-no-cluster-descriptor");goto done;}
 replacement=copy(NULL,0,result);
 if(replacement){append(replacement,cluster);release(result);result=replacement;event("legacy-adapter-display-property-injected");}
 done:
 if(info)release(info);
 if(type_key)release(type_key);
 if(display_key)release(display_key);
 return result;
}

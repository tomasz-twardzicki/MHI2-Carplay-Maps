/* SPDX-License-Identifier: GPL-3.0-or-later
 * Reference-counted CF provider. QNX runs it below the actual v1.2.0 cores;
 * host sanitizer runs use a small legacy-core test double.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
typedef int32_t Status;
enum{STR=1,NUM,DICT,ARRAY};
typedef struct Obj{int kind,refs,count;int64_t value;char text[192],keys[32][80];struct Obj *items[32];}Obj;
static int live,info_calls,property_calls,copy_calls,fail_copy,fail_string,stock_extra,stock_error,stock_wrong,constructing;
static void *saved_server;static const void *saved_property,*saved_qualifier;static uint32_t saved_flags;static Status *saved_error;
int legacy_test_args(void*s,uint32_t f,const void*p,const void*q,Status*e){return saved_server==s&&saved_flags==f&&saved_property==p&&saved_qualifier==q&&saved_error==e;}
int kCFLDictionaryKeyCallBacksCFLTypes,kCFLDictionaryValueCallBacksCFLTypes,kCFLArrayCallBacksCFLTypes;
static Obj *make(int k){Obj *o=calloc(1,sizeof(*o));assert(o);o->kind=k;o->refs=1;live++;return o;}
const void *CFRetain(const void *p){Obj *o=(Obj *)p;assert(o&&o->refs>0);o->refs++;return o;}
void CFRelease(const void *p){Obj *o=(Obj *)p;int i;if(!o)return;assert(o->refs>0);if(--o->refs)return;for(i=0;i<o->count;i++)CFRelease(o->items[i]);free(o);live--;}
unsigned long CFGetTypeID(const void *p){return ((const Obj *)p)->kind;}
unsigned long CFArrayGetTypeID(void){return ARRAY;}
unsigned long CFDictionaryGetTypeID(void){return DICT;}
unsigned char CFEqual(const void *a,const void *b){const Obj*x=a,*y=b;assert(x->kind==STR&&y->kind==STR);return !strcmp(x->text,y->text);}
void *CFStringCreateWithCString(void *allocator,const char *s,uint32_t encoding){Obj *o;assert(!allocator&&encoding==0x08000100U);if(fail_string&&!constructing){fail_string--;return NULL;}o=make(STR);assert(strlen(s)<sizeof(o->text));strcpy(o->text,s);return o;}
void *CFDictionaryCreateMutable(void *allocator,long n,const void *k,const void *v){assert(!allocator&&!n&&k==&kCFLDictionaryKeyCallBacksCFLTypes&&v==&kCFLDictionaryValueCallBacksCFLTypes);return make(DICT);}
void *CFArrayCreateMutable(void *allocator,long n,const void *cb){assert(!allocator&&!n&&cb==&kCFLArrayCallBacksCFLTypes);return make(ARRAY);}
void *CFNumberCreateInt64(int64_t v){Obj*o=make(NUM);o->value=v;return o;}
void CFArrayAppendValue(void *p,const void *v){Obj*o=p;assert(o->kind==ARRAY&&o->count<32&&v);o->items[o->count++]=(Obj*)CFRetain(v);}
long CFArrayGetCount(const void *p){const Obj*o=p;assert(o->kind==ARRAY);return o->count;}
const void *CFArrayGetValueAtIndex(const void *p,long i){const Obj*o=p;assert(o->kind==ARRAY&&i>=0&&i<o->count);return o->items[i];}
void *CFArrayCreateMutableCopy(void *allocator,long n,const void *p){const Obj*o=p;Obj*c;int i;assert(!allocator&&!n&&o->kind==ARRAY);if(++copy_calls==fail_copy)return NULL;c=make(ARRAY);for(i=0;i<o->count;i++)CFArrayAppendValue(c,o->items[i]);return c;}
const void *CFDictionaryGetValue(const void *p,const void *key){const Obj*o=p,*k=key;int i;assert(o->kind==DICT&&k->kind==STR);for(i=0;i<o->count;i++)if(!strcmp(o->keys[i],k->text))return o->items[i];return NULL;}
void CFDictionarySetValue(void *p,const void *key,const void *value){Obj*o=p;const Obj*k=key;int i;assert(o->kind==DICT&&k->kind==STR&&value);for(i=0;i<o->count;i++)if(!strcmp(o->keys[i],k->text))break;if(i==o->count){assert(i<32);strcpy(o->keys[i],k->text);o->count++;}CFRetain(value);CFRelease(o->items[i]);o->items[i]=(Obj*)value;}
Status CFDictionarySetInt64(void *p,const void *k,int64_t n){void *v=CFNumberCreateInt64(n);CFDictionarySetValue(p,k,v);CFRelease(v);return 0;}
int64_t CFDictionaryGetInt64(const void *p,const void *k,Status *error){const Obj*o=CFDictionaryGetValue(p,k);if(error)*error=(o&&o->kind==NUM)?0:-1;return o&&o->kind==NUM?o->value:0;}
Status CFDictionarySetCString(void *p,const void *k,const char *s,size_t n){void *v;assert(n==(size_t)-1);v=CFStringCreateWithCString(NULL,s,0x08000100U);if(!v)return -1;CFDictionarySetValue(p,k,v);CFRelease(v);return 0;}
static void put(void*d,const char*k,const void*v){void*s=CFStringCreateWithCString(NULL,k,0x08000100U);assert(s);CFDictionarySetValue(d,s,v);CFRelease(s);}
static void num(void*d,const char*k,int v){void*s=CFStringCreateWithCString(NULL,k,0x08000100U);assert(s);CFDictionarySetInt64(d,s,v);CFRelease(s);}
static Obj*get(const void*d,const char*k){Obj key;memset(&key,0,sizeof(key));key.kind=STR;strcpy(key.text,k);return (Obj*)CFDictionaryGetValue(d,&key);}
static void text(void*d,const char*k,const char*v){Obj*o=make(STR);strcpy(o->text,v);put(d,k,o);CFRelease(o);}
void *AirPlayReceiverServerPlatformCopyProperty(void*s,uint32_t flags,const void*p,const void*q,Status*error){
 Obj*arr,*d;if(!property_calls){saved_server=s;saved_flags=flags;saved_property=p;saved_qualifier=q;saved_error=error;}property_calls++;if(error)*error=stock_error;
 if(stock_wrong)return make(STR);
 constructing++;arr=make(ARRAY);d=make(DICT);num(d,"widthPixels",1264);num(d,"heightPixels",640);num(d,"widthPhysical",206);num(d,"heightPhysical",104);text(d,"uuid","main-screen-unchanged");CFArrayAppendValue(arr,d);CFRelease(d);
 if(stock_extra){d=make(DICT);num(d,"type",111);CFArrayAppendValue(arr,d);CFRelease(d);}constructing--;return arr;
}
void *AirPlayCopyServerInfo(void*s,const void*d,const void*i,Status*error){
 typedef void*(*Fn)(void*,uint32_t,const void*,const void*,Status*);
 Fn property=(Fn)dlsym(RTLD_DEFAULT,"AirPlayReceiverServerPlatformCopyProperty");Obj*info=make(DICT);void *key,*array;(void)d;(void)i;info_calls++;
 key=CFStringCreateWithCString(NULL,"displays",0x08000100U);array=property(s,0,key,NULL,error);CFRelease(key);put(info,"displays",array);CFRelease(array);num(info,"features",0);return info;
}
void legacy_test_reset(int error,int extra,int wrong,int copy_fail){info_calls=property_calls=copy_calls=0;stock_error=error;stock_extra=extra;stock_wrong=wrong;fail_copy=copy_fail;fail_string=0;}
int legacy_test_live(void){return live;}
int legacy_test_info_calls(void){return info_calls;}
void legacy_test_fail_string(void){fail_string=1;}
#ifdef LEGACY_CORE_DOUBLE
/* Host-only old-core double, separated from the CF provider in its own DSO. */
#error Build the host legacy double from test_legacy_core.c instead
#endif

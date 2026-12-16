/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual core + reference-counted CF doubles, through the exported hook.
 */
static void *property_test_symbol(const char *);
#define main ignored_fixture_main
#include FIXTURE
#undef main

static const char *omitted_api, *fail_string_name;
static char preference_root[256];
static void preference(int mode) {
 char path[512];FILE *f;snprintf(path,sizeof(path),"%s/adapter-cluster.state",preference_root);
 if(mode<0){unlink(path);return;}
 f=fopen(path,"wb");assert(f);
 fputs(mode?"format=1\nenabled=1\ngeneration=1\ncrc32=1178897c\n":"format=1\nenabled=0\ngeneration=1\ncrc32=a8835294\n",f);
 assert(!fclose(f));
}
static int fail_copy, real_calls;
static void *expected_server;
static const void *expected_property, *expected_qualifier;
static uint32_t expected_flags;
static OSStatus real_status;
static Obj *real_result;
static OSStatus *expected_error;

static unsigned long p_type(const void *p) { return ((const Obj *)p)->kind; }
static unsigned long p_array_type(void) { return ARRAY; }
static unsigned long p_dict_type(void) { return DICT; }
static unsigned char p_equal(const void *a,const void *b) {
 const Obj *x=a,*y=b;assert(x->kind==STRING&&y->kind==STRING);return !strcmp(x->text,y->text);
}
static long p_count(const void *p) { const Obj *o=p;assert(o->kind==ARRAY);return o->count; }
static const void *p_value(const void *p,long i) { const Obj *o=p;assert(o->kind==ARRAY&&i>=0&&i<o->count);return o->items[i]; }
static void *p_copy(void *a,long n,const void *p) {
 const Obj *o=p;Obj *copy;int i;assert(!a&&!n&&o->kind==ARRAY);if(fail_copy)return NULL;
 copy=new_obj(ARRAY);for(i=0;i<o->count;i++)cf_append(copy,o->items[i]);return copy;
}
static int64_t p_number(const void *p,const void *key,OSStatus *error) {
 const Obj *s=key;Obj *o;assert(s->kind==STRING);o=lookup(p,s->text);
 if(error)*error=(o&&o->kind==NUMBER)?0:-1;return o&&o->kind==NUMBER?o->number:0;
}
static void *p_string(void *a,const char *s,uint32_t encoding) {
 if(fail_string_name&&!strcmp(s,fail_string_name))return NULL;
 return cf_string(a,s,encoding);
}
static void *p_stock(void *server,uint32_t flags,const void *property,const void *qualifier,OSStatus *error) {
 assert(server==expected_server&&flags==expected_flags&&property==expected_property&&qualifier==expected_qualifier);
 assert(error==expected_error);real_calls++;if(error)*error=real_status;
 return real_result?(void *)keep(real_result):NULL;
}
static void *property_test_symbol(const char *name) {
 if(omitted_api&&!strcmp(name,omitted_api))return NULL;
#define P(n,f) if(!strcmp(name,n))return (void *)f
 P("CFStringCreateWithCString",p_string);P("CFArrayAppendValue",cf_append);P("CFDictionaryGetInt64",p_number);P("CFEqual",p_equal);P("CFGetTypeID",p_type);P("CFArrayGetTypeID",p_array_type);
 P("CFDictionaryGetTypeID",p_dict_type);P("CFArrayCreateMutableCopy",p_copy);
 P("CFArrayGetCount",p_count);P("CFArrayGetValueAtIndex",p_value);
 P("AirPlayReceiverServerPlatformCopyProperty",p_stock);
#undef P
 return NULL;
}
static void *call(Obj *property,OSStatus *error) {
 static int server,qualifier;expected_server=&server;expected_property=property;
 expected_qualifier=&qualifier;expected_flags=0x5a17c3e9U;expected_error=error;
 return AirPlayReceiverServerPlatformCopyProperty(expected_server,expected_flags,property,expected_qualifier,error);
}
static Obj *main_display(void) {
 Obj *d=create_dictionary();assert(d);assert(!set_int(d,"widthPixels",1264));assert(!set_int(d,"heightPixels",640));
 assert(!set_int(d,"widthPhysical",206));assert(!set_int(d,"heightPhysical",104));
 assert(!set_cstring(d,"uuid","e5f7a68d-7b0f-4305-984b-974f677a150b"));return d;
}
static void check_main(const Obj *d) {
 assert(number(d,"widthPixels")==1264&&number(d,"heightPixels")==640);
 assert(number(d,"widthPhysical")==206&&number(d,"heightPhysical")==104);
 assert(!strcmp(string(d,"uuid"),"e5f7a68d-7b0f-4305-984b-974f677a150b"));
}
int main(void) {
 Obj *property,*other,*stock,*main,*result,*alt,*reference;OSStatus status;int cases=0,i;
 const char *apis[]={"CFStringCreateWithCString","CFArrayAppendValue","CFDictionaryGetInt64","CFEqual","CFGetTypeID","CFArrayGetTypeID","CFDictionaryGetTypeID", "CFArrayCreateMutableCopy","CFArrayGetCount","CFArrayGetValueAtIndex"};
 setenv("CARPLAY_ALTSCREEN_LOG","/dev/null",1);
#ifdef __QNXNTO__
 strcpy(preference_root,"/dev/shmem");
#else
 strcpy(preference_root,"/tmp/adapter-XXXXXX");
 assert(mkdtemp(preference_root));
#endif
 setenv("CPVC_DISPLAY_STATE_DIR",preference_root,1);
 setenv("CPMAP_CARD_STATE_DIR","/nonexistent-property-test",1);
 property=make_string("displays");other=make_string("audioFormats");main=main_display();stock=create_array();cf_append(stock,main);
 real_result=stock;setenv("CARPLAY_ALTSCREEN_ENABLE","1",1);
 preference(-1);status=123;result=call(property,&status);assert(result==stock&&!status);drop(result);cases++;
 preference(1);setenv("CARPLAY_ALTSCREEN_ENABLE","0",1);
 result=call(property,&status);assert(result==stock);drop(result);cases++;setenv("CARPLAY_ALTSCREEN_ENABLE","1",1);
 for(i=0;i<2;i++){
  result=call(property,i?NULL:&status);assert(result&&result!=stock&&result->kind==ARRAY&&result->count==2);
  assert(stock->count==1&&result->items[0]==main);check_main(main);
  alt=result->items[1];reference=create_alt_display();assert(reference);
  assert(number(alt,"type")==111&&number(alt,"widthPixels")==800&&number(alt,"heightPixels")==480);
  assert(number(alt,"widthPhysical")==number(reference,"widthPhysical")&&number(alt,"maxFPS")==number(reference,"maxFPS"));
  assert(!strcmp(string(alt,"uuid"),string(reference,"uuid"))&&!strcmp(string(alt,"initialURL"),string(reference,"initialURL")));
  assert(number(lookup(lookup(alt,"viewAreas")->items[0],"safeArea"),"widthPixels")==
         number(lookup(lookup(reference,"viewAreas")->items[0],"safeArea"),"widthPixels"));
  drop(reference);drop(result);cases++;
 }
 result=call(other,&status);assert(result==stock);drop(result);cases++;
 result=call(NULL,&status);assert(result==stock);drop(result);cases++;
 real_status=-6742;result=call(property,&status);assert(result==stock&&status==-6742);drop(result);real_status=0;cases++;
 real_result=NULL;result=call(property,&status);assert(!result&&!status);real_result=stock;cases++;
 for(i=0;i<(int)(sizeof(apis)/sizeof(apis[0]));i++){
  omitted_api=apis[i];result=call(property,&status);assert(result==stock&&!status);drop(result);cases++;
 }omitted_api=NULL;
 fail_copy=1;result=call(property,&status);assert(result==stock);drop(result);fail_copy=0;cases++;
 fail_number=1;result=call(property,&status);assert(result==stock);drop(result);fail_number=0;cases++;
 real_result=main;result=call(property,&status);assert(result==main);drop(result);real_result=stock;cases++;
 real_result=create_array();result=call(property,&status);assert(result==real_result&&!result->count);drop(result);drop(real_result);real_result=stock;cases++;
 alt=create_alt_display();cf_append(stock,alt);drop(alt);result=call(property,&status);assert(result==stock&&result->count==2);drop(result);cases++;
 fail_string_name="displays";result=call(property,&status);assert(result==stock);drop(result);cases++;
 fail_string_name="type";result=call(property,&status);assert(result==stock);drop(result);cases++;fail_string_name=NULL;
 /* /info's old builder must not append a second cluster to this response. */
 {Obj *info=create_dictionary();put(info,"displays",stock);assert(!append_alt_display(info));assert(lookup(info,"displays")->count==2);drop(info);cases++;}
 /* More than one legitimate stock display must retain order and identity. */
 drop(stock);stock=create_array();cf_append(stock,main);alt=main_display();cf_append(stock,alt);real_result=stock;
 result=call(property,&status);assert(result!=stock&&result->count==3&&result->items[0]==main&&result->items[1]==alt);drop(result);drop(alt);cases++;
 drop(stock);stock=create_array();cf_append(stock,main);cf_append(stock,other);real_result=stock;
 result=call(property,&status);assert(result==stock);drop(result);cases++;
 omitted_api="AirPlayReceiverServerPlatformCopyProperty";result=call(property,&status);assert(!result&&status==-1);omitted_api=NULL;cases++;
 /* Persistent opt-in is strict and defaults off on malformed input. */
 preference(0);assert(!adapter_cluster_preference());cases++;
 preference(1);assert(adapter_cluster_preference());cases++;
 {char path[512];FILE *f;snprintf(path,sizeof(path),"%s/adapter-cluster.state",preference_root);
  f=fopen(path,"ab");assert(f);fputs("extra",f);assert(!fclose(f));assert(!adapter_cluster_preference());cases++;
  f=fopen(path,"wb");assert(f);fputs("format=1\nenabled=1\ngeneration=1\ncrc32=00000000\n",f);assert(!fclose(f));assert(!adapter_cluster_preference());cases++;
  assert(!unlink(path));
#ifndef __QNXNTO__
  assert(!symlink("/dev/null",path));assert(!adapter_cluster_preference());assert(!unlink(path));cases++;
  assert(!mkdir(path,0700));assert(!adapter_cluster_preference());assert(!rmdir(path));cases++;
  assert(!mkfifo(path,0600));assert(!adapter_cluster_preference());assert(!unlink(path));cases++;
#endif
 }
#ifndef __QNXNTO__
 assert(!rmdir(preference_root));
#endif
 check_main(main);drop(stock);drop(main);drop(property);drop(other);assert(live==0);
 printf("DISPLAY_PROPERTY_PASS cases=%d stock_calls=%d main_unchanged=1 leaks=0\n",cases,real_calls);return 0;
}

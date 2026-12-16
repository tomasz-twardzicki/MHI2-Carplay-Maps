/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
typedef int32_t Status;
void *AirPlayReceiverServerPlatformCopyProperty(void *,uint32_t,const void *,const void *,Status *);
void stock_reset(void *,Status);
int stock_matches(void *,uint32_t,const void *,const void *,Status *);
#ifdef PROPERTY_STOCK_SHIM
static void *saved_server,*saved_result;
static const void *saved_property,*saved_qualifier;
static uint32_t saved_flags;
static Status saved_status,*saved_error;
void stock_reset(void *result,Status status){saved_result=result;saved_status=status;}
int stock_matches(void *s,uint32_t f,const void *p,const void *q,Status *e){
 return saved_server==s&&saved_flags==f&&saved_property==p&&saved_qualifier==q&&saved_error==e;
}
void *AirPlayReceiverServerPlatformCopyProperty(void *s,uint32_t f,const void *p,const void *q,Status *e){
 saved_server=s;saved_flags=f;saved_property=p;saved_qualifier=q;saved_error=e;
 if(e)*e=saved_status;return saved_result;
}
#else
int main(void){
 static int server,property,qualifier,result;int enabled,err,has_error,has_result,cases=0;
 char root[256],path[512];FILE *file;
#ifdef __QNXNTO__
 strcpy(root,"/dev/shmem");
#else
 strcpy(root,"/tmp/adapter-abi-XXXXXX");
 if(!mkdtemp(root))return 43;
#endif
 snprintf(path,sizeof(path),"%s/adapter-cluster.state",root);
 setenv("CPVC_DISPLAY_STATE_DIR",root,1);
 setenv("CARPLAY_ALTSCREEN_ENABLE","1",1);setenv("CARPLAY_ALTSCREEN_LOG","/dev/null",1);
 for(enabled=0;enabled<2;enabled++){
  if(enabled){file=fopen(path,"wb");if(!file)return 44;fputs("format=1\nenabled=1\ngeneration=1\ncrc32=1178897c\n",file);if(fclose(file))return 45;}else unlink(path);
  for(err=0;err<2;err++)for(has_error=0;has_error<2;has_error++)for(has_result=0;has_result<2;has_result++){
   Status status=123,expected=err?-6742:0;Status *error=has_error?&status:NULL;void *value=has_result?&result:NULL;
   stock_reset(value,expected);
   if(AirPlayReceiverServerPlatformCopyProperty(&server,0x5a17c3e9U,&property,&qualifier,error)!=value||
      (error&&status!=expected)||!stock_matches(&server,0x5a17c3e9U,&property,&qualifier,error)){
    puts("PROPERTY_ABI_FAIL");return 42;
   }cases++;
  }
 }
 unlink(path);
#ifndef __QNXNTO__
 rmdir(root);
#endif
 printf("PROPERTY_ABI_PASS cases=%d all_five_arguments_preserved=1\n",cases);return 0;
}
#endif

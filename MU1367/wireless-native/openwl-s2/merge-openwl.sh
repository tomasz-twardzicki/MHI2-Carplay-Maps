#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Read-only transformation of lsd.sh / bundles.properties: the old wireless stack out, the one-shot OPENWL block in.
set -e
kind=$1;input=$2;output=$3
test "$input" != "$output"
case "$kind" in
lsd)
 awk '
 {
  lines[NR]=$0
  if($0=="# OMONOB_WMAPS_WIRELESS_BEGIN"){if(block||beg++)bad=1;block=1;remove[NR]=1;next}
  if(block){remove[NR]=1;if($0=="# OMONOB_WMAPS_WIRELESS_END"){block=0;ends++}else if($0!="[ -x /mnt/app/carplaymaps/start-wireless-maps.sh ] && /mnt/app/carplaymaps/start-wireless-maps.sh </dev/null >/dev/null 2>&1 &")bad=1;next}
  if($0 ~ /OPENWL/)bad=1
  if($0 ~ /^[ \t]*#/)next
  if($0 ~ /-Xbootclasspath\/p:/){
   if($0 !~ /^[ \t]*BOOTCLASSPATH="\$BOOTCLASSPATH -Xbootclasspath\/p:[^" \t]+"[ \t]*$/||insert){bad=1;next}
   insert=NR
   match($0,/-Xbootclasspath\/p:[^" \t]+/);n=split(substr($0,RSTART+18,RLENGTH-18),items,":")
   for(i=1;i<=n;i++){
    if(items[i] ~ /\/(CarPlayWireless-(CP|SI|Touch)-55915411|WirelessMapsBootstrap|MU1367WirelessPhone)\.jar$/)continue
    if(length(items[i]))kept=kept (kept==""?"":":") items[i]
   }
  }
  if($0 ~ /^[ \t]*\$J9[ \t]/){j9=NR;launches++}
 }
 END {
  if(bad||block||beg!=ends||launches!=1||!insert||insert>j9||kept=="")exit 9
  for(row=1;row<=NR;row++){
   if(row==insert){
    print "# OPENWL_BEGIN one-shot trial: HMI_TRIAL is deleted before the JAR is used, so the next start is clean"
    print "# KEEP: every start, until three starts in a row end within 3 minutes; then KEEP is removed (way out without a screen or SSH)"
    print "OPENWL="
    print "OWP=/mnt/persist/wlcp"
    print "OWJ=$BASE_DIR/lsd/jars/@JAR@"
    print "OWG=$BASE_DIR/lsd/jars/@GUIDE@"
    print "OWA=$BASE_DIR/lsd/jars/@AUDIO@"
    print "OWT=$BASE_DIR/lsd/jars/@TILE@"
    print "if [[ ${RUN_MODE} != \"swdl\" ]] && [ -r \"$OWJ\" ] && [ -r \"$OWG\" ] && [ -r \"$OWA\" ] && [ -r \"$OWT\" ]; then"
    print " if [ -e $OWP/KEEP ]; then"
    print "  OWN=0; [ -e $OWP/STARTS ] && read OWN < $OWP/STARTS"
    print "  case \"$OWN\" in 0) OWN=1;; 1) OWN=2;; 2) OWN=3;; *) OWN=;; esac"
    print "  if [ -n \"$OWN\" ] && ( echo $OWN > $OWP/STARTS ) 2>/dev/null; then"
    print "   OPENWL=\"$OWJ:$OWG:$OWA:$OWT:\""
    print "   ( PATH=/proc/boot:/bin:/usr/bin:$PATH; sync; sleep 180 && [ \"$(cat $OWP/STARTS)\" = $OWN ] && rm -f $OWP/STARTS ) </dev/null >/dev/null 2>&1 &"
    print "  else"
    print "   ( PATH=/proc/boot:/bin:/usr/bin:$PATH; echo 1 > $OWP/FELL_BACK; rm -f $OWP/KEEP $OWP/STARTS; sync ) >/dev/null 2>&1"
    print "  fi"
    print " elif [ -e $OWP/HMI_TRIAL ]; then"
    print "  ( PATH=/proc/boot:/bin:/usr/bin:$PATH; rm -f $OWP/HMI_TRIAL; sync ) >/dev/null 2>&1"
    print "  [ -e $OWP/HMI_TRIAL ] || OPENWL=\"$OWJ:$OWG:$OWA:$OWT:\""
    print " fi"
    print "fi"
    print "( echo \"hmi=${OPENWL:-off}\" > /ramdisk/openwl-hmi ) 2>/dev/null"
    print "BOOTCLASSPATH=\"$BOOTCLASSPATH -Xbootclasspath/p:${OPENWL}" kept "\""
    print "# OPENWL_END"
   }else if(!remove[row])print lines[row]
  }
 }' "$input" > "$output";;
bundles)
 awk '
 {
  lines[NR]=$0
  if($0=="# OMONOB_WMAPS_BUNDLE_BEGIN"){if(block||beg++)bad=1;block=1;remove[NR]=1;next}
  if(block){
   remove[NR]=1
   if($0=="# OMONOB_WMAPS_BUNDLE_END"){block=0;ends++;next}
   if($0 ~ /^Bundle.Name.[0-9][0-9] = WirelessCarPlayMaps$/){s=$0;sub(/^Bundle.Name./,"",s);sub(/ =.*$/,"",s);old=s+0;names++}
   else if($0 ~ /^Bundle.Activator.[0-9][0-9] = org.omonob.cpmap.wireless.WirelessMapsBootstrap$/)acts++
   else bad=1
   next
  }
  if($0 ~ /^[ \t]*#/)next
  if($0 ~ /WirelessMapsBootstrap|WirelessCarPlayMaps/)bad=1
  if($0 ~ /^Bundle.Startup.Lateload[ \t]*=/){late=NR;lates++}
 }
 END {
  if(bad||block||beg!=ends||lates!=1||(beg&&(names!=1||acts!=1)))exit 9
  if(beg){
   s=lines[late];sub(/^[^=]*=[ \t]*/,"",s);n=split(s,ids,",")
   for(i=1;i<=n;i++){gsub(/[ \t]/,"",ids[i]);if(ids[i]+0==old){found++;continue};keep=keep sep ids[i];sep=","}
   if(found!=1||keep=="")exit 9
   lines[late]="Bundle.Startup.Lateload = " keep
  }
  for(row=1;row<=NR;row++)if(!remove[row])print lines[row]
 }' "$input" > "$output";;
connectivity)
 # input and output hashes are both pinned by control.sh
 awk '{sub(/"exec":"\/eso\/bin\/apps\/btstack"/,"\"exec\":\"/mnt/ota/btstack_wrap.sh\"");print}' "$input" > "$output";;
*)exit 2;;
esac
test -s "$output"

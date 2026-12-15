#!/bin/sh
# Builds the autostarting rescue SD card ZIP.
#   sh build.sh <out dir>
set -eu
H=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"; O=$(cd "$1" && pwd)
C=$O/card
rm -rf "$C"
cp -R "$H/card" "$C"
find "$C" -name .DS_Store -delete
# Same CRLF form as the MQB toolbox card's metainfo2.txt.
awk '{sub(/\r$/,"");printf "%s\r\n",$0}' "$H/metainfo2.src.txt" > "$C/metainfo2.txt"
python3 -I "$H/hash_card.py" fill "$C"
cp "$H/README.md" "$C/UITUNE_RESCUE_README.md"
Z=$O/MU1367_UI-tuning_rescue_p1a-3-rollback.zip
rm -f "$Z"
(cd "$C" && zip -qrX "$Z" .)
shasum -a 256 "$Z"

#!/bin/sh
# Pull study exports from the hosted server into study/data/hosted/ (ignored by git).
# Then remove from the server every file that is safely saved here and is a P01 or PILOT export,
# so a second person who forgets to change the ID from P01 does not collide with the first.
# Needs: the admin token in ~/.runbrief/hosted-admin-token.txt, and `fly` logged in for the removal.
set -eu
APP=${APP:-run-brief-fed7b4}
URL=https://$APP.fly.dev
OUT=$(cd "$(dirname "$0")" && pwd)/data/hosted
TOKEN=$(cat ~/.runbrief/hosted-admin-token.txt)
mkdir -p "$OUT"
TMP=$(mktemp -d)
curl -fsS -H "Authorization: Bearer $TOKEN" -o "$TMP/e.zip" "$URL/api/study/exports.zip"
unzip -q -o "$TMP/e.zip" -d "$TMP/x" 2>/dev/null || { echo "no exports on the server"; exit 0; }
for f in "$TMP"/x/*.json; do
  [ -e "$f" ] || continue
  n=$(basename "$f")
  if [ ! -e "$OUT/$n" ]; then cp "$f" "$OUT/$n"; echo "new: $n"; fi
  case "$n" in
    P01-*|PILOT*)
      # ponytail: file names come from our own server (ID pattern + timestamp + hex), so safe in a shell command
      if cmp -s "$f" "$OUT/$n"; then
        fly ssh console -a "$APP" -C "rm -f /data/$n" >/dev/null 2>&1 && echo "removed from server: $n"
      fi ;;
  esac
done
ls "$OUT" | sed 's/-.*//' | sort | uniq -c

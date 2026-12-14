#!/bin/bash
# wait until every named chunk has its tally, or about 9.5 minutes
end=$((SECONDS+520))
while [ $SECONDS -lt $end ]; do
  ok=1; for c in "$@"; do [ -f /tmp/audit/findings/$c.tally.json ] || ok=0; done; [ $ok = 1 ] && sleep 45
  [ $ok = 1 ] && break; sleep 10
done
for c in "$@"; do
  if [ -f /tmp/audit/findings/$c.tally.json ]; then python3 -c "
import json,sys
c=sys.argv[1]; t=json.load(open(f'/tmp/audit/findings/{c}.tally.json')); f=json.load(open(f'/tmp/audit/findings/{c}.json'))
print(c,'reviewed',t.get('records_reviewed'),'findings',len(f),'unreachable',len(t.get('sources_unreachable',[])))" $c
  else echo "$c not finished"; fi
done

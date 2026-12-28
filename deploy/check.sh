#!/usr/bin/env bash
# Check a running site from outside: bash deploy/check.sh https://example.com
# (add -k as second argument for a test certificate). It sends one short conversation, no vote.
set -euo pipefail
SITE=${1:?usage: check.sh https://your-domain [-k]}
CURL=(curl -sS --max-time 90 ${2:-})
fails=0

check() { # name, expected text, actual text
  if grep -qiE -- "$2" <<<"$3"; then echo "ok    $1"; else echo "FAIL  $1"; fails=$((fails + 1)); fi
}
status() { "${CURL[@]}" -o /dev/null -w '%{http_code}' "$SITE$1"; }
say() {
  "${CURL[@]}" -H 'Content-Type: application/json' "$SITE/api/chat" \
    -d "{\"session_id\": \"$session\", \"message\": \"$1\"}"
}

for page in / /prix /confidentialite /robots.txt /sitemap.xml /api/health /api/market; do
  check "$page answers" '^200$' "$(status "$page")"
done
check "unknown page is a 404" '^404$' "$(status /rien)"
check "API manual is closed" '^404$' "$(status /api/docs)"

headers=$("${CURL[@]}" -D - -o /dev/null "$SITE/")
for header in content-security-policy strict-transport-security x-content-type-options x-frame-options; do
  check "header $header" "^$header:" "$headers"
done

funds=$("${CURL[@]}" "$SITE/api/funds")
check "funds are loaded" '"code"' "$funds"

session="check-$(date +%s)-$RANDOM"
say "J'ai 1000 TND" >/dev/null
say "12 mois" >/dev/null
say "oui" >/dev/null
answer=$(say "un peu inquiet")
check "conversation ends with an answer" '^event: answer' "$answer"
check "answer has the disclaimer" 'pas un conseil' "$answer"

if [ "$fails" -gt 0 ]; then echo "$fails check(s) failed"; exit 1; fi
echo "All good."

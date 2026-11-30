#!/usr/bin/env bash
# Usage: bash .agents/skills/mealmate-submission-check/scripts/check.sh <repo-url-or-local-path>
# Clones the COMMITTED state into a temp folder, starts it with docker compose and no .env, and checks the basics.
set -u
SRC="${1:-.}"
TMP="$(mktemp -d)"
pass=0; fail=0
ok(){ echo "PASS: $1"; pass=$((pass+1)); }
bad(){ echo "FAIL: $1"; fail=$((fail+1)); }

git clone --quiet "$SRC" "$TMP/repo" || { echo "FAIL: cannot clone $SRC"; exit 1; }
cd "$TMP/repo" || exit 1

[ -f docker-compose.yml ] && ok "docker-compose.yml present" || bad "docker-compose.yml missing"
[ -f .env.example ] && ok ".env.example present" || bad ".env.example missing"
[ ! -f .env ] && ok "no .env committed" || bad ".env is committed"
grep -Eq '3000:3000' docker-compose.yml 2>/dev/null && ok "port 3000 mapped" || bad "3000:3000 not found in docker-compose.yml"

if git grep -Eq '(gsk_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})'; then
  bad "possible secret key found in repo"
else
  ok "no obvious secret keys"
fi

LOC=$(git ls-files '*.js' '*.jsx' '*.ts' '*.tsx' '*.py' '*.css' | xargs cat 2>/dev/null | wc -l)
if [ "${LOC:-0}" -ge 300 ]; then ok "$LOC lines of code"; else bad "only ${LOC:-0} lines of code (need 300+)"; fi

if docker compose up --build -d >/dev/null 2>&1; then
  ok "docker compose up --build succeeded"
else
  bad "docker compose up --build failed"
  docker compose logs 2>/dev/null | tail -30
fi

for i in $(seq 1 40); do
  curl -fs http://localhost:3000/api/health >/dev/null 2>&1 && break
  sleep 3
done
curl -fs http://localhost:3000/api/health >/dev/null 2>&1 && ok "/api/health OK" || bad "/api/health failed"
curl -fs http://localhost:3000/ 2>/dev/null | grep -qi 'mealmate' && ok "main page mentions MealMate" || bad "main page does not mention MealMate"
RESP=$(curl -fs -X POST http://localhost:3000/api/chat -H 'Content-Type: application/json' -d '{"message":"veg biryani under 200"}' 2>/dev/null)
[ -n "$RESP" ] && ok "/api/chat answers without any keys" || bad "/api/chat gave no answer"

docker compose down -v >/dev/null 2>&1
echo "passed=$pass failed=$fail"
[ "$fail" -eq 0 ]

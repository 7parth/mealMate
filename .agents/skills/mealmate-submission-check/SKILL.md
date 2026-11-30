---
name: mealmate-submission-check
description: Use before declaring any milestone done and before final submission, to verify MealMate starts from a fresh clone with docker compose and no keys, and meets the hackathon build rules.
---

# Submission check for MealMate

Hackathon rules: public GitHub repo, `docker-compose.yml` that starts the app with one command, an app that opens on a mapped port and shows the real main screen, no secret keys needed to start, `.env.example` with placeholders, 300+ lines of own code. Submission is allowed only once, so this check must pass.

## Run it

1. Commit everything first. The script clones the committed state, not your working folder.
2. Run: `bash .agents/skills/mealmate-submission-check/scripts/check.sh .`
3. Fix every `FAIL`, commit, and run again until the last line shows `failed=0`.

## Manual checks the script cannot do

- Open http://localhost:3000 in Chrome. The MealMate screen appears (not a default page).
- Type `veg biryani under 200`. Ranked options appear with final prices labelled simulated.
- Add an item, confirm, and a demo order number appears. No real order or payment is implied.
- Stop and remove containers, delete `.env` if present, and repeat once more.
- GitHub: repo visibility is Public, README has the one-line start command, no keys in the git history (`git log -p | grep -Ei "gsk_|sk-|AIza"` finds nothing).
- Commit history shows steady work during the hackathon, not one giant paste.

## Submission package

Three items: GitHub repo link, YouTube video link (public or unlisted, 3 minutes or less), pitch deck PDF with the key points written as text (problem and solution, who it is for and how many, what it depends on and what happens if it becomes costly or stops, launch plan). A live link is optional.

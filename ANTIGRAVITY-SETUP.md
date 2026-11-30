# MealMate: Antigravity setup guide

## 1. Put the files in your repo

Unzip into the ROOT of your GitHub repo so you have:

```
AGENTS.md
.gitignore  .env.example  .dockerignore
.agents/skills/mealmate-docker-keyless/SKILL.md
.agents/skills/mealmate-price-engine/SKILL.md
.agents/skills/mealmate-intent-parser/SKILL.md
.agents/skills/mealmate-voice-pipeline/SKILL.md
.agents/skills/mealmate-submission-check/SKILL.md  (+ scripts/check.sh)
.agents/workflows/verify-clean-start.md
.agents/workflows/seed-data.md
```

Commit it. Then open the repo folder in Antigravity. This guide file itself can stay outside the repo.

## 2. Settings to check (Antigravity)

- Permissions: terminal commands on "Request review". Add these to the allow list so you are not prompted constantly: `npm`, `node`, `docker compose`, `git status`, `git diff`, `git add`, `git commit`, `bash .agents/skills/mealmate-submission-check/scripts/check.sh`. If your version has a Terminal Sandbox toggle, leave it off if Docker commands fail inside it.
- Artifact / plan review: "Agent decides".
- Browser JavaScript execution: "Request review" (or off). You do not need the agent browser.
- Strict mode: off (it forces a prompt on everything and ignores your allow list).
- Workspace isolation / outside-folder access: leave on or "Always ask".
- MCP servers: add none. Nothing here needs them and each one costs context.
- Model: the free tier reportedly keeps only Gemini 4 Hydrogen from 30 Nov. Use whatever the model picker shows. Quota is weekly and unpublished, so keep prompts small and specific.
- Voice: use Wispr Flow to dictate your prompts into the Antigravity prompt box (the hackathon expects building by voice).

## 3. Confirm it loaded

Open the Customizations panel (the "..." menu in the agent panel). You should see the rule (`AGENTS.md`), five skills and two workflows. If skills are missing, check that the folder is `.agents/skills/<name>/SKILL.md` (the older `.agent/skills` also works).

## 4. Kickoff prompts (paste one at a time, review, commit)

**Prompt 1: skeleton that boots in Docker**
> Read AGENTS.md and use the mealmate-docker-keyless skill. Create the minimal project: frontend (React + Vite + Tailwind) showing a MealMate home screen with a text box, mic button and three example prompt chips; backend (Node 20 + Express) serving it plus GET /api/health and a stub POST /api/chat; Dockerfile and docker-compose.yml. Goal: `docker compose up --build` on a fresh clone with no .env opens http://localhost:3000. Do not add features yet. Commit when it works.

**Prompt 2: data and price engine**
> Run the /seed-data workflow, then use the mealmate-price-engine skill to build backend/src/price.js, the ranking function, and backend/test/price.test.js. Make `npm test` pass. Commit.

**Prompt 3: intent parser and chat**
> Use the mealmate-intent-parser skill. Build the rule-based parser with tests for every listed phrase, then wire POST /api/chat to: parse -> ask for missing info (address) -> search and rank -> return a short reply with options. Keep it working with no keys. Commit.

**Prompt 4: cart and demo checkout**
> Add the cart (add/remove items by chat and by buttons), recalculated totals, the confirmation step that reads back restaurant, items, platform, address and final amount, and POST /api/order that requires confirm:true and stores a demo order in storage/orders.json. Label everything as simulated. Commit.

**Prompt 5: UI polish**
> Improve the frontend: restaurant cards with a price breakdown for Swiggy vs Zomato, cheapest badge, live transcript area, language switcher (Marathi, Hindi, English), cart panel, offline-mode badge, mobile-friendly layout. Do not change the API. Commit.

**Prompt 6: voice**
> Use the mealmate-voice-pipeline skill. Add Web Speech API input with the language switcher, spoken replies with speechSynthesis, optional Groq transcription and Sarvam voice behind env keys, per-IP rate limit, and the fallback notices. The app must still work with no keys. Commit.

**Prompt 7: final check**
> Run the /verify-clean-start workflow and fix everything it reports. Also write README.md with the one-line start command, the architecture, the fallback chains, and the optional keys.

## 5. Splitting work across three teammates

Each teammate uses their own Google account (separate quota) and their own branch or folder: A = Docker + backend + price engine, B = frontend UI, C = intent parser + voice. Merge often, and run /verify-clean-start before every merge to main.

## 6. Keep an eye on

- Every prompt: say which skill to use by name, and name the files to touch.
- Avoid "review the whole repo" prompts; they burn quota.
- Never paste real keys into prompts, files or commits.
- Submit with a buffer. Run the check script one last time from a fresh clone before you submit, because you can submit only once.

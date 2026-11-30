# Verify clean start

Checks that MealMate starts from a fresh clone with one command and no keys.

## Steps

1. Run `git status`. If there are uncommitted changes, commit them with a meaningful message first.
2. Load the `mealmate-submission-check` skill.
3. Run `bash .agents/skills/mealmate-submission-check/scripts/check.sh .`
4. For every `FAIL`, find the cause, fix it with the smallest change, commit, and run the script again.
5. When the last line shows `failed=0`, list the manual checks from the skill and ask the user to confirm them in Chrome.
6. Report the result in three lines: what passed, what was fixed, what still needs a human.

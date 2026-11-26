# Changelog

## 1.2.0 (2026-11-26)

- Humanizer checks for AI tone: stacked hedges, conclusion openers, filler vocabulary, "not only X but also Y", trailing "-ing" clauses, sycophantic openers, upbeat closers, "whether you're" hooks, and uniform sentence rhythm.
- New human-tone step in the humanizer gate. It applies to all writing the skill produces, not only prompts.
- The installer keeps your `"keep"` words in `flow-slop.json` when you update.
- `field-notes.md` ships as a clean template with no personal notes.

## 1.1.0 (2026-11-26)

- Works in Codex as well as Claude Code. It uses the skill's own folder instead of fixed paths, and asks a numbered list of questions when there's no question tool.
- New humanizer, written from scratch for this skill. It never rewrites spoken lines, keeps a lower-case writing style lower case, and flags prompts over 260 words.
- Asks whether you have your own script: write one, polish yours, or use yours word for word.
- With a reference image attached, the character description is now a short 30-50 word anchor. A long description pulled her away from the reference.
- Every clip starts from one approved master still instead of the previous clip's last frame, because chaining the clips made the character drift.
- Added an installer, README, MIT license and tests.

## 1.0.0 (2026-11-26)

- First version: shot plans, the 12 rules, the prompt template, the humanizer step, asking for missing details, and hook and story writing when the character talks.

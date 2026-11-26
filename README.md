# flow: a Google Flow prompter skill

A skill for Claude Code and Codex that turns a video idea into a shot plan for [Google Flow](https://labs.google/flow), with prompts you can paste straight in.

It's built around the ways Flow tends to break: faces morphing, a character turning into someone else by clip 3, people and objects nobody asked for, made-up dialogue, subtitles, a camera that won't stay still. Every rule in the skill is there to stop one of those.

## What you get

Give it an idea (and a reference image of your character, if you have one). If you leave out key details, it asks first:

- **Length:** 8s, 15s, 30s, 60s
- **Format:** 9:16, 16:9 or 1:1
- **Talking:** to camera, voiceover only, or natural sounds only
- **Script:** write one for me / polish mine / use mine word for word
- **Extras:** music, subtitles, sound effects, anything else

Then you get a plan:

1. **Brief:** what the video is, length, format, which model to draft on
2. **Assets:** which images to prepare, plus one approved "master still" every clip starts from
3. **Story and script** (if she talks): a hook in the first 2 seconds, setup, turn, payoff, lines sized to fit each 8-second clip
4. **Shot list:** start and end pose for every clip, so the clips cut together
5. **Prompts:** one per clip, ready to paste, about 150-250 words each
6. **How the clips join**, an **audio plan**, **edit notes**, and the **3 clips most likely to fail**, each with a backup

Before you see anything, it all goes through a built-in humanizer (`humanize.py`). That fixes AI-sounding wording and flags the things Flow handles badly: mood words a camera can't film, "8k masterpiece" tag soup, "no morphing" lines, two camera moves in one shot, signs with readable text, and lines too long to say in one clip.

## Install

You need Python 3 for the humanizer. It uses only the standard library.

```bash
git clone https://github.com/phatlines/googleflow-prompter.git google-flow-prompter
cd google-flow-prompter
./install.sh
```

That copies the skill into:

| Tool | Folder |
|---|---|
| Claude Code | `~/.claude/skills/flow` |
| Codex | `~/.agents/skills/flow` |

Options:

```bash
./install.sh --claude      # Claude Code only
./install.sh --codex       # Codex only
./install.sh --link        # symlink instead of copy, for editing the skill itself
```

If your tool reads skills from a different folder, set `CLAUDE_SKILLS_DIR` or `CODEX_SKILLS_DIR`, or copy the `flow/` folder there yourself. Updating is `git pull` and then `./install.sh` again. Your `field-notes.md` and the words you put under `"keep"` in `flow-slop.json` stay as they are.

**Windows:** copy the `flow` folder into `%USERPROFILE%\.claude\skills\` or `%USERPROFILE%\.agents\skills\`.

Start a new session after installing so the tool picks up the skill.

## Use

| | Claude Code | Codex |
|---|---|---|
| Full plan | `/flow <idea>` | `$flow <idea>` |
| One prompt | `/flow shot <description>` | `$flow shot <description>` |
| Fix a bad result | `/flow fix <prompt or what went wrong>` | `$flow fix ...` |
| Save a lesson | `/flow add <tip>` | `$flow add <tip>` |
| Show your lessons | `/flow notes` | `$flow notes` |

Example:

```
/flow my gym character does squats and talks about her knee pain, 22 seconds, vertical
```

Attach your character's reference images in the same message.

## Getting good results in Flow

The plan explains all of this. These four matter most:

- **Upload real reference images,** split into single images (front, profile, face). A 3-panel sheet uploaded as one image can come back as a 3-panel video.
- **Make one master still** of your character in the scene and compare it to the reference at full size. Start every clip from that same still. Don't start clip 2 from clip 1's last frame and clip 3 from clip 2's: each copy adds drift, and by clip 3 she's a different person.
- **Keep the description short when a reference is attached.** The image carries the face. A long description fights it.
- **One action and one camera move per clip.** Draft on a cheap model, then render the final on the best one.

## Make it yours

- **`flow/field-notes.md`** holds your lessons. The skill reads it first every time, and it overrides the built-in rules. Add to it with `/flow add <tip>`.
- **`flow/flow-slop.json`** is the humanizer's word list. Put words you actually use under `"keep"` so they're never changed. Add new AI tells under `"words"` (swapped automatically) or `"structures"` (flagged for a rewrite).

## What the humanizer catches (and what it doesn't)

It catches common AI phrasing: stock words, hedges, filler openers and closers, uniform sentence rhythm, and prompts over the length Flow handles well. It also fixes what's mechanical (dashes, curly quotes, invisible characters).

It doesn't catch every AI-sounding sentence. Most of the tone work is done by the model following the rewrite step in `flow/SKILL.md`. Read the final plan yourself before you post or share it.

## Other AI tools

`flow/SKILL.md` is plain Markdown. Any agent that supports Agent Skills folders can use the `flow/` folder as it is. In a chat-only tool, paste `SKILL.md` in as instructions and run the humanizer yourself:

```bash
python3 flow/humanize.py my-plan.md --report
```

## Files

```
flow/
  SKILL.md            the skill: rules, prompt template, plan format
  humanize.py         the humanizer (Python 3, standard library only)
  flow-slop.json      the humanizer's word list
  field-notes.md      your lessons, read first every time
  agents/openai.yaml  name and description shown in Codex's skill list
install.sh            installer for Claude Code and Codex
```

## License

MIT. See [LICENSE](LICENSE).

#!/usr/bin/env python3
"""
humanize.py - clean an AI-written Google Flow plan or prompt before a person sees it.

Auto-fixes (safe, mechanical):
  - invisible characters (zero-width, BOM, tag characters, odd spaces)
  - typography: em/en dashes, curly quotes, ellipsis, bullets
  - stock AI words and phrases from flow-slop.json ("words", "phrases")

Never rewrites anything inside "double quotes": those are spoken lines.

Flags for a hand rewrite (exit code 1 while any remain):
  - patterns in flow-slop.json "structures" (mood words, tag soup, "no morphing"...)
  - a quoted line too long to say in one 8s clip, or with slop inside it
  - a ``` prompt block too long for Veo to follow

Usage:
  python3 humanize.py draft.md --report            # print cleaned text, report to stderr
  python3 humanize.py draft.md -o draft.md --report
  python3 humanize.py draft.md --json
  cat draft.md | python3 humanize.py - --report
"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

DEFAULT_LEXICON = Path(__file__).resolve().parent / "flow-slop.json"
MAX_LINE_WORDS = 20     # about what fits naturally in one 8s clip
MAX_PROMPT_WORDS = 260  # past this, Veo starts dropping or blending instructions

URL_RE = re.compile(r"(?:https?://|www\.)\S+")
QUOTE_RE = re.compile(r'"[^"\n]{1,400}"')
FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
GONE = "\x01"  # marks a deleted phrase until punctuation and capitals are tidied


def load_lexicon(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def shield(pattern, text, tag):
    """Swap matches for placeholders so later passes can't touch them."""
    saved = []

    def put(m):
        saved.append(m.group(0))
        return f"\x00{tag}{len(saved) - 1}\x00"

    return pattern.sub(put, text), saved


def unshield(text, saved, tag):
    for i, value in enumerate(saved):
        text = text.replace(f"\x00{tag}{i}\x00", value)
    return text


def strip_invisible(text, lex):
    hits = []
    for entry in lex["invisible"]:
        lo, _, hi = entry["cp"].partition("-")
        lo = int(lo[2:], 16)
        hi = int(hi[2:], 16) if hi else lo
        chars = f"[{re.escape(chr(lo))}-{re.escape(chr(hi))}]"
        n = len(re.findall(chars, text))
        if n:
            hits.append({"name": f"{entry['cp']} {entry['name']}", "count": n})
            text = re.sub(chars, "" if entry["action"] == "delete" else " ", text)
    stray = sum(unicodedata.category(c) == "Cf" for c in text)
    if stray:
        hits.append({"name": "other invisible format characters", "count": stray})
        text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return text, hits


def fix_typography(text, lex):
    hits = []
    for entry in lex["typographic"]:
        ch = entry["from"]
        n = text.count(ch)
        if not n:
            continue
        hits.append({"name": f"{ch} {entry['name']}", "count": n})
        if ch == "—":                                   # em dash
            # before punctuation or a line end it just goes; elsewhere it becomes a comma
            text = re.sub(r"[ \t]*—[ \t]*(?=[,.;:!?\n]|$)", "", text)
            text = re.sub(r"[ \t]*—[ \t]*", ", ", text)
        elif ch == "–":                                 # en dash
            text = re.sub(r"(?<=\d)[ \t]*–[ \t]*(?=\d)", "-", text)
            text = re.sub(r"[ \t]+–[ \t]*(?=[,.;:!?\n]|$)", "", text)
            text = re.sub(r"[ \t]+–[ \t]+", ", ", text)
            text = text.replace("–", "-")
        else:
            text = text.replace(ch, entry["to"])
    return text, hits


def writes_capitals(text):
    """True if the writer starts most sentences upper case (respect a lower-case voice)."""
    starts = re.findall(r"(?:^|[.!?][ \t]+)[ \t]*([A-Za-z])", text, re.M)
    return bool(starts) and sum(c.isupper() for c in starts) * 2 >= len(starts)


def swap_words(text, lex, capitals):
    keep = {k.lower() for k in lex.get("keep", [])}
    entries = [e for e in lex["phrases"] + lex["words"] if e["find"].lower() not in keep]
    entries.sort(key=lambda e: len(e["find"]), reverse=True)   # phrases before their words
    hits = []
    for entry in entries:
        pattern = re.compile(r"\b" + r"\s+".join(map(re.escape, entry["find"].split())) + r"\b",
                             re.I)
        found = pattern.findall(text)
        if not found:
            continue
        hits.append({"find": entry["find"], "replace": entry["replace"] or "(deleted)",
                     "count": len(found), "family": entry["family"]})
        repl = entry["replace"]

        def sub(m, repl=repl):
            if not repl:
                return GONE
            return repl[0].upper() + repl[1:] if m.group(0)[0].isupper() else repl

        text = pattern.sub(sub, text)

    # A deletion at the start of a sentence: drop the punctuation it leaves behind
    # ("Great question! We..." -> "We...") and restore the capital.
    def start(m):
        nxt = m.group(3)
        return m.group(1) + (nxt.upper() if capitals else nxt)

    text = re.sub(r"(^[ \t]*|[.!?][ \t]+)((?:\x01[ \t]*[,;:!?.]*[ \t]*)+)(\S)", start, text,
                  flags=re.M)
    # Mid-sentence deletions: close the gap there and nowhere else.
    text = re.sub(r",?[ \t]*\x01[ \t]*([,.;:!?])", r"\1", text)
    text = re.sub(r"[ \t]*\x01[ \t]*", " ", text)
    return text, hits


def find_rhythm(text):
    """Flag prose paragraphs whose sentences all run about the same length."""
    flags = []
    prose = FENCE_RE.sub("", QUOTE_RE.sub('""', text))
    for para in re.split(r"\n\s*\n", prose):
        lines = [ln.strip() for ln in para.splitlines()
                 if ln.strip() and not re.match(r"\s*(?:[-*+>|#]|\d+[.)])", ln)]
        sents = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(lines))
                 if re.search(r"[A-Za-z]", s)]
        if len(sents) < 4:
            continue
        counts = [len(s.split()) for s in sents]
        mean = sum(counts) / len(counts)
        spread = (sum((c - mean) ** 2 for c in counts) / len(counts)) ** 0.5
        if mean >= 6 and spread < 2.5:
            flags.append({"name": "Uniform sentence rhythm (every sentence about the same length)",
                          "count": 1,
                          "fix": "Vary the length: join two short sentences, or cut a long one "
                                 "down to a punch.",
                          "examples": [sents[0][:60]]})
    return flags


def find_tells(text, lex):
    flags = []
    prose = QUOTE_RE.sub('""', text)   # judge the writing, not the spoken lines
    for s in lex["structures"]:
        found = [m.group(0) for m in re.finditer(s["regex"], prose, re.M)]
        if found:
            flags.append({"name": s["name"], "count": len(found), "fix": s["fix"],
                          "examples": sorted(set(found))[:5]})
    flags.extend(find_rhythm(text))

    keep = {k.lower() for k in lex.get("keep", [])}
    slop = [e["find"] for e in lex["words"] + lex["phrases"] if e["find"].lower() not in keep]
    for q in QUOTE_RE.findall(text):
        words = len(q.strip('"').split())
        if words > MAX_LINE_WORDS:
            flags.append({"name": f"Spoken line too long for one clip ({words} words)",
                          "count": 1,
                          "fix": f"Keep each line under ~{MAX_LINE_WORDS} words or split it across clips.",
                          "examples": [q[:60] + ("..." if len(q) > 60 else "")]})
        inside = [w for w in slop if re.search(r"\b" + re.escape(w) + r"\b", q, re.I)]
        if inside:
            flags.append({"name": "Stock AI word inside a spoken line (left as is)",
                          "count": len(inside),
                          "fix": "Reword it the way a person would say it, unless it's the user's own line.",
                          "examples": [q[:60]] + inside})

    for i, block in enumerate(FENCE_RE.findall(text), 1):
        n = len(block.split())
        if n > MAX_PROMPT_WORDS:
            flags.append({"name": f"Prompt block {i} too long ({n} words)", "count": 1,
                          "fix": f"Keep each prompt under ~{MAX_PROMPT_WORDS} words: a 30-50 word "
                                 "character anchor when a reference is attached, tight movement, "
                                 "nothing the image already shows.",
                          "examples": [block.strip().split("\n")[0][:60]]})
    return flags


def humanize(text, lex):
    capitals = writes_capitals(text)
    text, invisible = strip_invisible(text, lex)
    text, urls = shield(URL_RE, text, "U")
    text, typography = fix_typography(text, lex)   # straight quotes first, so lines are findable
    text, quotes = shield(QUOTE_RE, text, "Q")
    text, words = swap_words(text, lex, capitals)
    text = unshield(text, quotes, "Q")
    text = unshield(text, urls, "U")
    text = text.strip() + "\n"
    return text, {"invisible": invisible, "typography": typography, "words": words,
                  "tells": find_tells(text, lex)}


def print_report(report, out=sys.stderr):
    fixed = sum(h["count"] for k in ("invisible", "typography", "words") for h in report[k])
    print(f"\nHUMANIZE REPORT: {fixed} fixed automatically, "
          f"{len(report['tells'])} to rewrite by hand", file=out)
    for h in report["invisible"]:
        print(f"  invisible   {h['count']:>3}x  {h['name']}", file=out)
    for h in report["typography"]:
        print(f"  typography  {h['count']:>3}x  {h['name']}", file=out)
    for h in report["words"]:
        print(f"  words       {h['count']:>3}x  {h['find']} -> {h['replace']}", file=out)
    if report["tells"]:
        print("\nREWRITE BY HAND", file=out)
        for h in report["tells"]:
            print(f"  {h['count']:>3}x  {h['name']}\n        {h['fix']}", file=out)
            if h.get("examples"):
                print(f"        found: {' | '.join(h['examples'])}", file=out)
    if not fixed and not report["tells"]:
        print("  clean", file=out)
    print("", file=out)


def main():
    ap = argparse.ArgumentParser(description="Clean an AI-written Google Flow plan or prompt.")
    ap.add_argument("input", nargs="?", default="-", help="file to clean, or - for stdin")
    ap.add_argument("-o", "--out", help="write the cleaned text here (can be the input file)")
    ap.add_argument("--report", action="store_true", help="print what changed to stderr")
    ap.add_argument("--json", action="store_true", help="print {text, report} as JSON")
    ap.add_argument("--lexicon", default=str(DEFAULT_LEXICON), help="path to flow-slop.json")
    args = ap.parse_args()

    raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    clean, report = humanize(raw, load_lexicon(args.lexicon))

    if args.json:
        print(json.dumps({"text": clean, "report": report}, indent=2, ensure_ascii=False))
    elif args.out:
        Path(args.out).write_text(clean, encoding="utf-8")
    else:
        sys.stdout.write(clean)
    if args.report:
        print_report(report)
    sys.exit(1 if report["tells"] else 0)


if __name__ == "__main__":
    main()

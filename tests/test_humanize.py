"""Run from the repo root: python3 -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "flow"
sys.path.insert(0, str(SKILL))
import humanize  # noqa: E402

LEX = humanize.load_lexicon(SKILL / "flow-slop.json")


def run(text):
    return humanize.humanize(text, LEX)


def tell_names(report):
    return " | ".join(t["name"] for t in report["tells"])


class AutoFixes(unittest.TestCase):
    def test_em_dash_and_curly_quotes(self):
        out, _ = run("She waits — then smiles. “Okay.”")
        self.assertEqual(out, 'She waits, then smiles. "Okay."\n')

    def test_stock_words_swapped(self):
        out, _ = run("We leverage soft light in order to sell it.")
        self.assertEqual(out, "We use soft light to sell it.\n")

    def test_deleted_opener_keeps_capital_and_drops_orphan_punctuation(self):
        out, _ = run("Great question! Here's the thing — we'll keep it static.")
        self.assertEqual(out, "We'll keep it static.\n")

    def test_lowercase_voice_left_lowercase(self):
        out, _ = run("great question! we keep it static. it works.")
        self.assertEqual(out, "we keep it static. it works.\n")

    def test_spoken_lines_never_rewritten(self):
        line = '"We need to leverage this, moreover."'
        out, report = run(f"She says: {line}")
        self.assertIn(line, out)
        self.assertIn("spoken line", tell_names(report))

    def test_keep_list_respected(self):
        lex = dict(LEX, keep=["leverage"])
        out, _ = humanize.humanize("We leverage it.", lex)
        self.assertEqual(out, "We leverage it.\n")

    def test_urls_untouched(self):
        out, _ = run("See https://example.com/leverage—here now.")
        self.assertIn("https://example.com/leverage—here", out)


    def test_untouched_text_keeps_its_spacing(self):
        text = "```\n./install.sh --claude      # Claude only\n```\n\nRun `$flow fix ...` now.\n"
        out, _ = run(text)
        self.assertEqual(out, text)

    def test_mid_sentence_deletion_closes_gap(self):
        out, _ = run("It works, at the end of the day.")
        self.assertEqual(out, "It works.\n")

    def test_em_dash_at_line_end_just_goes(self):
        out, _ = run("Hold the frame —\nthen cut.")
        self.assertEqual(out, "Hold the frame\nthen cut.\n")


class Flags(unittest.TestCase):
    def test_flow_tells_flagged(self):
        _, report = run(
            "STYLE: 8k masterpiece, stunning look.\n"
            "CAMERA: slow push-in then pan left.\n"
            "ACTION: she sits, then stands, then walks, then waves.\n"
            "A sign that reads OPEN.\n"
            "AVOID: no morphing.\n")
        names = tell_names(report)
        for expected in ("Mood word", "tag soup", "Naming the failure", "camera move",
                         "then", "Readable text"):
            self.assertIn(expected, names)

    def test_long_spoken_line_flagged(self):
        line = " ".join(["word"] * 25)
        _, report = run(f'She says: "{line}"')
        self.assertIn("too long for one clip", tell_names(report))

    def test_long_prompt_block_flagged(self):
        block = "```\n[SHOT 1: test]\n" + "word " * 300 + "\n```"
        _, report = run(block)
        self.assertIn("Prompt block 1 too long", tell_names(report))

    def test_clean_prompt_passes(self):
        prompt = (
            "```\n[SHOT 1.2: she reaches the platform edge]\n"
            "Photoreal, 16:9, 35mm film look. An empty train platform, cold fluorescent light.\n"
            "START: she stands by the bench.\n"
            "ACTION:\n0-3s: she steps to the yellow line.\n3-8s: she exhales.\n"
            "CAMERA: medium shot, eye level, 50mm, slow push-in. Single continuous shot, no cuts.\n"
            'AUDIO: tunnel hum. She says quietly: "Come on. You\'re late." Only this line is spoken.\n'
            "AVOID: subtitles, captions, background music\n```\n")
        out, report = run(prompt)
        self.assertEqual(report["tells"], [])
        self.assertEqual(out, prompt)


class ToneChecks(unittest.TestCase):
    def assertFlags(self, text, name):
        _, report = run(text)
        self.assertIn(name, tell_names(report))

    def assertClean(self, text):
        _, report = run(text)
        self.assertEqual(report["tells"], [])

    def test_stacked_hedge(self):
        self.assertFlags("This may potentially help the scene.", "Stacked hedges")

    def test_conclusion_opener(self):
        self.assertFlags("Ultimately, the light does the work.", "Conclusion opener")

    def test_significance_vocabulary(self):
        self.assertFlags("A seamless journey through the landscape.",
                         "Significance filler vocabulary")

    def test_not_only_but_also(self):
        self.assertFlags("It is not only cheap but also loud.", "Not only X but also Y")

    def test_trailing_ing_clause(self):
        self.assertFlags("The sale ran all week, highlighting the new range.",
                         "Trailing -ing clause")

    def test_sycophantic_opener(self):
        self.assertFlags("Absolutely! Here is the plan.", "Sycophantic opener")

    def test_uniform_rhythm_flagged(self):
        text = ("The room is quiet and cold. The door is open at the far end. "
                "The light is low and warm. The floor is wet from the rain. "
                "The bench is empty by the wall.")
        self.assertFlags(text, "Uniform sentence rhythm")

    def test_varied_rhythm_passes(self):
        text = ("She waits. The bus is late again, and the rain has soaked through her coat "
                "before it finally turns the corner. Nobody else is here. Good.")
        self.assertNotIn("Uniform sentence rhythm", tell_names(run(text)[1]))

    def test_rhythm_ignores_prompt_blocks(self):
        block = "```\n" + "The camera holds on her face now. " * 6 + "\n```"
        self.assertNotIn("Uniform sentence rhythm", tell_names(run(block)[1]))

    def test_plain_plan_is_clean(self):
        self.assertClean("Shot 1 is a static medium of her at the bench. Use the 50mm lens.")


if __name__ == "__main__":
    unittest.main()

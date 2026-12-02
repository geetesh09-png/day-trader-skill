import json
import os
import re
import unittest

from _load import ROOT

SKILLS = ["trader-scanner", "trader-news", "trader-entry", "trader-exit", "trader-timemachine",
          "trader-risk", "trader-budget", "trader-broker", "trader-alerts", "trader-analyst",
          "trader-insider"]
# skills on the way to an order carry the safety words
ORDER_PATH = ["trader-scanner", "trader-entry", "trader-exit", "trader-timemachine", "trader-budget",
              "trader-insider", "trader-risk", "trader-broker", "trader-alerts"]
US_LEFTOVERS = ["New York", "NYSE", "Alpaca", "place_stock_order", "pdt_guard", "_usd\"", "TSLA",
                "Pelosi", "sec_user_agent", "Nasdaq Trader"]


def frontmatter(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return (m.group(1) if m else ""), text


def every_text_file():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for f in files:
            if f.endswith((".md", ".py", ".json", ".csv", ".txt", ".xml")) or f == "LICENSE":
                yield os.path.join(base, f)


class Repo(unittest.TestCase):
    def test_eleven_skill_folders_at_the_root(self):
        found = sorted(d for d in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, d, "SKILL.md")))
        self.assertEqual(found, sorted(SKILLS))

    def test_frontmatter_name_and_description(self):
        for s in SKILLS:
            fm, text = frontmatter(os.path.join(ROOT, s, "SKILL.md"))
            self.assertIn("name: %s\n" % s, fm + "\n", s)
            self.assertRegex(fm, r"description: ", s)
            self.assertGreater(len(fm), 200, "%s description is too thin" % s)
            self.assertGreater(len(text.splitlines()), 30, s)

    def test_order_path_skills_carry_the_safety_words(self):
        for s in ORDER_PATH:
            _, text = frontmatter(os.path.join(ROOT, s, "SKILL.md"))
            self.assertIn("not financial advice", " ".join(text.lower().split()), s)

    def test_the_broker_skill_keeps_the_one_rule(self):
        _, text = frontmatter(os.path.join(ROOT, "trader-broker", "SKILL.md"))
        low = " ".join(text.lower().split())
        for must in ("explicit yes", "one yes covers one ticket", "paper", "never in the chat", "cancel the other"):
            self.assertIn(must, low)

    def test_plugin_manifest(self):
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as fh:
            plugin = json.load(fh)
        self.assertEqual(plugin["skills"], "./")
        self.assertIn("NSE", plugin["description"])
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json")) as fh:
            market = json.load(fh)
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])

    def test_readme_lists_every_skill(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        self.assertTrue(readme.startswith("# The Day Trader skill, India edition"))
        self.assertIn("## Fine print", readme)
        for s in SKILLS:
            self.assertIn("/" + s, readme, s)

    def test_no_us_leftovers_in_the_tools_and_skills(self):
        for s in SKILLS:
            for f in os.listdir(os.path.join(ROOT, s)):
                if not f.endswith((".py", ".md", ".json")):
                    continue
                with open(os.path.join(ROOT, s, f), encoding="utf-8") as fh:
                    text = fh.read()
                for old in US_LEFTOVERS:
                    self.assertNotIn(old, text, "%s/%s: %s" % (s, f, old))

    def test_no_em_dashes(self):
        for path in every_text_file():
            rel = os.path.relpath(path, ROOT)
            if rel.startswith(os.path.join("tests", "fixtures")):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                self.assertNotIn("\u2014", fh.read(), rel)

    def test_every_tool_runs_on_python_3_8(self):
        for s in SKILLS:
            folder = os.path.join(ROOT, s)
            for f in os.listdir(folder):
                if not f.endswith(".py"):
                    continue
                with open(os.path.join(folder, f), encoding="utf-8") as fh:
                    src = fh.read()
                for bad in ("import zoneinfo", "from zoneinfo", ".removeprefix(", ".removesuffix("):
                    self.assertNotIn(bad, src, "%s/%s" % (s, f))
                self.assertNotRegex(src, r"(?m)^\s+match \w+.*:$", "%s/%s" % (s, f))
                self.assertNotRegex(src, r"(?<![\w.])(list|dict|tuple)\[", "%s/%s" % (s, f))

    def test_the_example_config(self):
        with open(os.path.join(ROOT, "trader-budget", "config.example.json")) as fh:
            cfg = json.load(fh)
        for k in ("budget", "max_loss_per_trade_inr", "max_daily_loss_inr", "max_trades_per_day",
                  "min_reward_risk", "require_stop", "no_entries_before", "no_entries_after", "flat_by",
                  "broker", "product"):
            self.assertIn(k, cfg, k)
        self.assertIs(cfg["paper"], True)
        self.assertIs(cfg["require_stop"], True)
        for off in ("allow_short", "allow_margin", "allow_options"):
            self.assertIs(cfg[off], False, off)
        self.assertEqual((cfg["product"], cfg["flat_by"]), ("MIS", "15:10"))

    def test_the_calendar_is_the_same_everywhere(self):
        """Each tool carries its own copy of the NSE calendar (no shared module): they must agree."""
        cals = {}
        for s, f in (("trader-scanner", "scan"), ("trader-entry", "entry"), ("trader-exit", "exit"),
                     ("trader-risk", "check"), ("trader-alerts", "alerts")):
            with open(os.path.join(ROOT, s, f + ".py"), encoding="utf-8") as fh:
                src = fh.read()
            a = src.index("NSE_HOLIDAYS = {")
            cals[s] = src[a:src.index("CALENDAR_YEARS", a)]
        first = list(cals.values())[0]
        for s, c in cals.items():
            self.assertEqual(c, first, s)


if __name__ == "__main__":
    unittest.main()

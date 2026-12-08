# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The left sidebar's three optional panels, and the local data behind them.

Two halves, tested the same way the rest of the shell's pure modules are: the text
rules in `left_panels.js` run through Node, so a claim about a label is a claim
about a function rather than about a QML binding; and the Python helper that
scans a folder, reads a quote file and speaks to a local model is exercised
against real temporary directories and a fake HTTP server.

The security questions get their own tests, because they are the reason these
panels are allowed to touch the disk at all: a symlink is refused, a path outside
the folder is refused, a non-image is refused, a quote file is bounded, and the
one network call refuses any host that is not loopback and never logs a prompt.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iarch.cli import shell_local_panels as panels  # noqa: E402

MODULE = ROOT / "iarch" / "shell" / "surfaces" / "sidebar" / "left_panels.js"
QML = ROOT / "iarch" / "shell" / "surfaces" / "sidebar" / "PureLeftPanel.qml"


def node(*arguments: str) -> str:
    binary = shutil.which("node")
    if binary is None:
        raise unittest.SkipTest("node is not installed")
    result = subprocess.run([binary, "-e", *arguments], capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return result.stdout


def call(expression: str) -> object:
    """Evaluate one expression against the module, and decode the JSON it prints."""
    script = (f"const m=require({json.dumps(str(MODULE))});"
              f"console.log(JSON.stringify({expression}))")
    return json.loads(node(script))


class PanelsArePureRules(unittest.TestCase):
    """`left_panels.js`: the text, the filtering and the arithmetic."""

    def test_only_the_three_panels_a_pack_may_name_are_known(self):
        self.assertEqual(["media", "assistant", "day"], call("m.PANELS"))
        self.assertEqual("day", call("m.panel('invented')"))
        self.assertEqual("assistant", call("m.panel('assistant')"))

    def test_a_picture_outside_the_folder_or_of_the_wrong_type_is_dropped(self):
        entries = [
            {"name": "good.png", "path": "/home/u/Pictures/good.png", "category": "Pictures"},
            {"name": "movie.mp4", "path": "/home/u/Pictures/movie.mp4", "category": "Pictures"},
            {"name": "escape.png", "path": "/home/u/Pictures/../../etc/shadow.png"},
            {"name": "empty.png", "path": ""},
            {"name": "noise.webp", "path": "/home/u/Pictures/noise.webp", "size": 2048},
        ]
        result = call(f"m.pictures({json.dumps(entries)})")
        self.assertEqual(["good.png", "noise.webp"], [item["name"] for item in result])
        self.assertEqual(2048, result[1]["size"])
        # No category means "Uncategorised", never an empty heading.
        self.assertEqual("Uncategorised", result[1]["category"])

    def test_a_picture_list_is_bounded(self):
        entries = [{"name": f"p{index}.png", "path": f"/p/p{index}.png"} for index in range(500)]
        self.assertLessEqual(len(call(f"m.pictures({json.dumps(entries)})")), 60)

    def test_categories_keep_the_order_they_appear_in(self):
        entries = [{"name": "a.png", "path": "/p/a.png", "category": "Screenshots"},
                   {"name": "b.png", "path": "/p/b.png", "category": "Wallpapers"},
                   {"name": "c.png", "path": "/p/c.png", "category": "Screenshots"}]
        self.assertEqual(["Screenshots", "Wallpapers"],
                         call(f"m.categories({json.dumps(entries)})"))

    def test_step_wraps_and_never_dead_ends(self):
        self.assertEqual(0, call("m.step(2, 3, 1)"))
        self.assertEqual(2, call("m.step(0, 3, -1)"))
        self.assertEqual(0, call("m.step(0, 0, 1)"))

    def test_an_empty_quote_file_says_so_rather_than_showing_a_blank_card(self):
        result = call("m.quote([], 0)")
        self.assertFalse(result["available"])
        self.assertEqual("0/0", result["counter"])
        self.assertIn("No quotes", result["text"])

    def test_a_quote_carries_its_source_and_a_counter(self):
        quotes = [{"text": "First", "source": "Anon"}, {"text": "Second", "source": ""}]
        self.assertEqual({"text": "Second", "source": "", "counter": "2/2", "available": True},
                         call(f"m.quote({json.dumps(quotes)}, 5)"))
        self.assertEqual(0, call(f"m.nextQuote(1, {len(quotes)})"))

    def test_a_quote_line_is_bounded_and_stripped_of_control_characters(self):
        quotes = [{"text": "a\u0000b" + "x" * 400}]
        result = call(f"m.quote({json.dumps(quotes)}, 0)")
        self.assertLessEqual(len(result["text"]), 240)
        self.assertNotIn("\u0000", result["text"])

    def test_nothing_playing_is_not_a_zero_length_track(self):
        result = call("m.mediaCard(null)")
        self.assertFalse(result["available"])
        self.assertEqual("", result["time"])
        self.assertEqual(0, result["progress"])

    def test_the_time_readout_is_the_one_the_pdf_prints(self):
        card = call("m.mediaCard({available: true, title: 'Song', position: 76, length: 224})")
        self.assertEqual("1:16 / 3:44", card["time"])
        self.assertAlmostEqual(76 / 224, card["progress"], places=6)

    def test_a_position_past_the_end_is_clamped_to_the_end(self):
        card = call("m.mediaCard({available: true, position: 900, length: 200})")
        self.assertEqual(1.0, card["progress"])

    def test_the_assistant_with_no_provider_explains_itself(self):
        result = call("m.assistant({configured: false})")
        self.assertFalse(result["ready"])
        self.assertEqual("Not configured", result["provider"])
        self.assertIn("Ollama", result["status"])
        self.assertEqual([], result["history"])

    def test_a_transcript_entry_is_bounded_and_its_role_is_one_of_two(self):
        history = [{"role": "system", "text": "x" * 9000}, {"role": "assistant", "text": "ok"}]
        result = call(f"m.assistant({{configured: true, history: {json.dumps(history)}}})")
        self.assertEqual("user", result["history"][0]["role"])
        self.assertEqual(2000, len(result["history"][0]["text"]))
        self.assertEqual("assistant", result["history"][1]["role"])

    def test_an_upper_case_picture_name_is_still_a_picture(self):
        entries = [{"name": "Holiday.PNG", "path": "/p/Holiday.PNG"}]
        self.assertEqual(["Holiday.PNG"], [item["name"] for item in call(f"m.pictures({json.dumps(entries)})")])

    def test_the_assistant_says_where_a_request_is_going_while_it_is_going(self):
        result = call("m.assistant({configured: true, provider: 'Local', sending: true})")
        self.assertTrue(result["ready"])
        self.assertEqual("sending to Local", result["status"])

    def test_the_transcript_is_bounded(self):
        history = [{"role": "user", "text": str(index)} for index in range(200)]
        self.assertEqual(40, len(call(f"m.assistant({{configured: true, history: {json.dumps(history)}}})")["history"]))

    def test_the_qml_file_draws_every_panel_the_module_names(self):
        text = QML.read_text(encoding="utf-8")
        for name in ("media", "assistant"):
            with self.subTest(panel=name):
                self.assertIn(f'root.resolved === "{name}"', text)
        # A picture is only ever drawn through a file URL the adapter proved.
        self.assertIn('"file://" + root.currentPicture.path', text)
        # Nothing in a pure surface may import a shell binding.
        self.assertNotIn("import Quickshell", text)


class HelperScansOneFolder(unittest.TestCase):
    """`shell_local_panels.py pictures`: what it lists, and what it refuses."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / "Pictures"
        self.folder.mkdir()
        for name in ("one.png", "two.jpg", "three.webp", "four.txt", "five.gif"):
            (self.folder / name).write_bytes(b"x" * 16)
        (self.folder / "Sub").mkdir()
        (self.folder / "Sub" / "deep.png").write_bytes(b"y" * 8)
        self.outside = Path(self.temp.name) / "outside.png"
        self.outside.write_bytes(b"z" * 8)

    def test_it_lists_the_four_drawable_types_one_level_deep_by_default(self):
        report = panels.scan_pictures(self.folder)
        self.assertTrue(report["available"])
        self.assertEqual(["one.png", "three.webp", "two.jpg"],
                         [item["name"] for item in report["pictures"]])
        self.assertEqual(2, report["skipped"])  # four.txt, five.gif

    def test_a_subfolder_becomes_its_own_category_when_asked_for(self):
        report = panels.scan_pictures(self.folder, depth=2)
        self.assertEqual(["deep.png"], [item["name"] for item in report["pictures"]
                                        if item["category"] == "Sub"])
        self.assertEqual("Pictures", next(item["category"] for item in report["pictures"]
                                          if item["name"] == "one.png"))

    def test_a_symlink_is_never_followed(self):
        (self.folder / "link.png").symlink_to(self.outside)
        report = panels.scan_pictures(self.folder)
        self.assertNotIn("link.png", [item["name"] for item in report["pictures"]])
        self.assertGreaterEqual(report["skipped"], 3)

    def test_a_fifo_is_skipped_rather_than_opened(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no mkfifo on this platform")
        os.mkfifo(self.folder / "pipe.png")
        report = panels.scan_pictures(self.folder)
        # A FIFO named .png is not a picture: lstat sees a FIFO, not a regular file.
        self.assertNotIn("pipe.png", [item["name"] for item in report["pictures"]])

    def test_a_folder_that_is_not_there_is_a_reason_and_not_a_crash(self):
        report = panels.scan_pictures(Path(self.temp.name) / "absent")
        self.assertFalse(report["available"])
        self.assertIn("not a folder", report["reason"])

    def test_the_list_is_capped(self):
        for index in range(70):
            (self.folder / f"extra{index}.png").write_bytes(b"x")
        self.assertLessEqual(len(panels.scan_pictures(self.folder)["pictures"]), 60)

    def test_the_default_folder_honours_xdg_pictures_dir(self):
        env = {"HOME": self.temp.name, "XDG_PICTURES_DIR": str(self.folder)}
        self.assertEqual(self.folder, panels.pictures_root(env))
        # A relative value is ignored rather than resolved against the cwd.
        self.assertEqual(Path(self.temp.name) / "Pictures",
                         panels.pictures_root({"HOME": self.temp.name,
                                               "XDG_PICTURES_DIR": "relative/path"}))

    def test_the_command_prints_json(self):
        result = subprocess.run([sys.executable, str(ROOT / "iarch/cli/shell_local_panels.py"),
                                 "pictures", "--json", "--folder", str(self.folder)],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(3, len(json.loads(result.stdout)["pictures"]))


class HelperReadsQuotes(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "quotes.txt"

    def test_a_missing_file_is_an_empty_list(self):
        self.assertEqual([], panels.read_quotes(self.path))

    def test_text_and_an_optional_source_per_line(self):
        self.path.write_text("First line -- Someone\n# a comment\n\nBare line\n -- only a source\n",
                             encoding="utf-8")
        # A line with a source and no text is dropped: there is nothing to read.
        self.assertEqual([{"text": "First line", "source": "Someone"},
                          {"text": "Bare line", "source": ""}],
                         panels.read_quotes(self.path))

    def test_an_oversized_file_is_refused_with_a_reason(self):
        self.path.write_bytes(b"x" * (panels.MAX_QUOTE_FILE + 1))
        self.assertRaises(panels.PanelError, panels.read_quotes, self.path)

    def test_the_list_is_bounded(self):
        self.path.write_text("\n".join(f"q{index}" for index in range(500)), encoding="utf-8")
        self.assertEqual(panels.MAX_QUOTE_LINES, len(panels.read_quotes(self.path)))

    def test_the_shipped_example_parses(self):
        example = ROOT / "data" / "quotes.example.txt"
        self.assertTrue(example.is_file(), "the shipped sample quote file is missing")
        entries = panels.read_quotes(example)
        self.assertGreaterEqual(len(entries), 3)
        self.assertTrue(all(entry["text"] for entry in entries))


class FakeProvider(BaseHTTPRequestHandler):
    """A loopback HTTP server that answers like a local model, or not at all."""

    response: bytes = b'{"response": "because of Rayleigh scattering"}'
    status = 200
    seen: list = []

    def do_POST(self):  # noqa: N802 - the name http.server requires
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        type(self).seen.append({"path": self.path, "body": json.loads(body)})
        self.send_response(type(self).status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(type(self).response)

    def log_message(self, *args):  # keep the test output clean
        return


class AssistantStaysLocal(unittest.TestCase):
    """The one network call: where it may go, and what it refuses to say."""

    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeProvider)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.host = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def setUp(self):
        FakeProvider.seen = []
        FakeProvider.status = 200
        FakeProvider.response = b'{"response": "because of Rayleigh scattering"}'

    def test_a_local_answer_is_returned_and_nothing_is_logged(self):
        result = panels.ask("why is the sky blue", model="llama3", host=self.host)
        self.assertTrue(result["sent"])
        self.assertEqual("because of Rayleigh scattering", result["response"])
        self.assertEqual("/api/generate", FakeProvider.seen[0]["path"])
        self.assertEqual("why is the sky blue", FakeProvider.seen[0]["body"]["prompt"])
        self.assertFalse(FakeProvider.seen[0]["body"]["stream"])
        # The return value carries no prompt and no host, so a caller that pastes it
        # into an issue pastes the answer and nothing about the question.
        self.assertEqual({"sent", "model", "response"}, set(result))

    def test_a_host_that_is_not_loopback_is_refused_before_a_connection(self):
        for host in ("http://example.com", "https://10.0.0.5:11434", "file:///etc/passwd"):
            with self.subTest(host=host):
                with self.assertRaises(panels.PanelError) as caught:
                    panels.ask("hello", host=host)
                self.assertIn("loopback", str(caught.exception))
        self.assertEqual([], FakeProvider.seen)

    def test_an_empty_prompt_is_not_sent(self):
        with self.assertRaises(panels.PanelError):
            panels.ask("   ", host=self.host)
        self.assertEqual([], FakeProvider.seen)

    def test_an_over_long_prompt_is_refused_rather_than_truncated(self):
        with self.assertRaises(panels.PanelError) as caught:
            panels.ask("x" * (panels.MAX_PROMPT + 1), host=self.host)
        self.assertIn("longer than", str(caught.exception))

    def test_a_dry_run_names_the_endpoint_without_the_prompt(self):
        result = panels.ask("a secret question", host=self.host, dry_run=True)
        self.assertFalse(result["sent"])
        self.assertNotIn("a secret question", json.dumps(result))
        self.assertEqual([], FakeProvider.seen)

    def test_an_http_error_is_a_sentence_and_not_a_traceback(self):
        FakeProvider.status = 500
        with self.assertRaises(panels.PanelError) as caught:
            panels.ask("hello", host=self.host)
        self.assertIn("HTTP 500", str(caught.exception))

    def test_an_answer_that_is_not_json_is_named(self):
        FakeProvider.response = b"<html>nope</html>"
        with self.assertRaises(panels.PanelError) as caught:
            panels.ask("hello", host=self.host)
        self.assertIn("not JSON", str(caught.exception))

    def test_an_answer_with_no_response_field_is_named(self):
        FakeProvider.response = b'{"models": []}'
        with self.assertRaises(panels.PanelError) as caught:
            panels.ask("hello", host=self.host)
        self.assertIn("no response field", str(caught.exception))

    def test_a_provider_that_is_not_running_says_where_it_looked(self):
        with self.assertRaises(panels.PanelError) as caught:
            panels.ask("hello", host="http://127.0.0.1:9", timeout=2)
        self.assertIn("127.0.0.1:9", str(caught.exception))

    def test_the_command_exits_1_and_says_why_on_a_refused_host(self):
        result = subprocess.run([sys.executable, str(ROOT / "iarch/cli/shell_local_panels.py"),
                                 "ask", "--host", "http://example.com", "hello"],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(1, result.returncode)
        self.assertIn("loopback", result.stderr)
        self.assertEqual("", result.stdout)


class WiredIntoTheShell(unittest.TestCase):
    """The surfaces and the adapter that carry the panels."""

    def test_the_left_panel_adapter_runs_argument_lists_only(self):
        text = (ROOT / "iarch" / "shell" / "services" / "LeftPanel.qml").read_text(encoding="utf-8")
        self.assertIn('["python3", helper, "pictures", "--json"', text)
        self.assertIn('["python3", helper, "ask", "--json"', text)
        self.assertNotIn("/bin/sh", text)
        self.assertNotIn("bash", text)

    def test_the_adapter_scans_only_while_the_sidebar_is_open(self):
        text = (ROOT / "iarch" / "shell" / "services" / "LeftPanel.qml").read_text(encoding="utf-8")
        self.assertIn("if (!active || !helper) return", text)
        self.assertIn("onActiveChanged: refresh()", text)

    def test_the_pack_variant_reaches_the_surface(self):
        window = (ROOT / "iarch" / "shell" / "services" / "SurfaceWindow.qml").read_text(encoding="utf-8")
        content = (ROOT / "iarch" / "shell" / "services" / "SurfaceContent.qml").read_text(encoding="utf-8")
        self.assertIn('registry.surfaces["sidebar-left"]', window)
        self.assertIn("leftPanel: root.leftPanelVariant", content)
        self.assertIn("sidebar.panels", content.replace("services.panels", "sidebar.panels"))

    def test_the_two_themes_that_name_a_panel_get_that_panel(self):
        for pack_id, expected in (("gold-noir", "media"), ("mauve-eclipse", "assistant")):
            layout = json.loads((ROOT / "data" / "themes" / pack_id / "layout.json").read_text())
            with self.subTest(pack=pack_id):
                self.assertEqual(expected, layout["surfaces"]["sidebar-left"]["variant"])
                self.assertTrue(layout["surfaces"]["sidebar-left"]["enabled"])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""PTY integration: pyte interprets curses' terminal stream into visible cells."""
from __future__ import annotations
import fcntl, json, os, pty, select, signal, struct, subprocess, sys, tempfile, termios, time, unittest
from pathlib import Path
try:
    import pyte
except ImportError:
    pyte = None
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "tests/fixtures/preflight"
GOLDEN = ROOT / "tests/fixtures/install_ui_pty"

@unittest.skipUnless(pyte, "pyte is required for PTY rendering tests")
class PtyWizard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.master = self.slave = -1; self.proc = None

    def _terminal(self, rows, cols, ascii_only):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate(); self.proc.wait(timeout=2)
        for fd in (self.master, self.slave):
            if fd >= 0:
                try: os.close(fd)
                except OSError: pass
        self.master, self.slave = pty.openpty()
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        env = dict(os.environ, TERM="vt100", NO_COLOR="1", HOME=self.tmp.name,
                   PYTHONPATH=str(ROOT))
        if ascii_only: env.update(LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
        else: env.update(LC_ALL="C.UTF-8", PYTHONUTF8="1")
        self.screen = pyte.Screen(cols, rows); self.stream = pyte.Stream(self.screen); self.raw = b""
        return env

    def _read(self, quiet=.1):
        last = time.monotonic()
        while time.monotonic() - last < quiet:
            ready, _, _ = select.select([self.master], [], [], quiet)
            if not ready: break
            try: data = os.read(self.master, 65536)
            except OSError: break
            if not data: break
            self.raw += data
            self.stream.feed(data.decode("utf-8", errors="replace")); last = time.monotonic()
        return "\n".join(self.screen.display)

    def _key(self, data, quiet=.1):
        os.write(self.master, data); return self._read(quiet)

    def _snapshot(self):
        return "\n".join(line.rstrip() for line in self.screen.display).rstrip() + "\n"

    def _start_app(self, rows, cols, ascii_only, fixture="arch-vanilla.json", bluetooth=False, nvidia=False):
        env = self._terminal(rows, cols, ascii_only)
        report = json.loads((REPORTS / fixture).read_text(encoding="utf-8"))
        # Keep fixture-origin hardware/distro facts, but make the test report install-eligible:
        # the Fedora production adapter is reached before this Arch wizard in install.sh.
        report.update(os="Arch Linux", os_id="arch", bluetooth=bluetooth, nvidia=nvidia,
                      live_media=False, pacman="Available", arch_based=False,
                      official_arch=True, blackarch=fixture == "blackarch.json")
        report_path = Path(self.tmp.name) / "report.json"; report_path.write_text(json.dumps(report))
        plan_path = Path(self.tmp.name) / "plan.json"
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "install_ui.py"), "--report",
                                      str(report_path), "--plan", str(plan_path)],
                                     stdin=self.slave, stdout=self.slave, stderr=self.slave,
                                     cwd=ROOT, env=env, close_fds=True)
        os.close(self.slave); self.slave = -1
        self._read()
        return plan_path

    def _check_frame(self, screen, step, name, previous=()):
        lines = screen.splitlines()
        self.assertTrue(any(f"Step {step} of 5" in row and name in row for row in lines), screen)
        self.assertTrue(any("Enter" in row and ("q" in row.lower() or "esc" in row.lower()) for row in lines), screen)
        top = next((row for row in lines if "┌" in row or "+" in row), None)
        bottom = next((row for row in reversed(lines) if "└" in row or "+" in row), None)
        self.assertIsNotNone(top, screen); self.assertIsNotNone(bottom, screen)
        left = min(i for i, char in enumerate(top) if char in "┌+")
        right = max(i for i, char in enumerate(top) if char in "┐+")
        self.assertEqual(right - left + 1, min(self.screen.columns - 4, 100), screen + "\\nRAW=" + repr(self.raw[-1500:]))
        for row_index, row in enumerate(lines):
            self.assertLessEqual(len(row), self.screen.columns, row)
            if row_index in (lines.index(top), len(lines) - 1 - lines[::-1].index(bottom)):
                self.assertTrue(not row[:left].strip() and not row[right+1:].strip(), row)
        for item in previous: self.assertNotIn(item, screen)
        self.assertNotIn("\x1b", screen); self.assertNotIn("^[", screen)

    def _flow(self, rows, cols, ascii_only):
        self._start_app(rows, cols, ascii_only)
        frames = [self._snapshot()]
        self._check_frame(frames[-1], 1, "Welcome")
        consent = self._key(b"\r")
        self.assertIn("noctalia-greeter-git", consent)
        self.assertIn("Arch User Repository (AUR)", consent)
        consent_path = GOLDEN / f"{cols}x{rows}-{'ascii' if ascii_only else 'unicode'}" / "consent.txt"
        if os.environ.get("UPDATE_PTY_GOLDENS"):
            consent_path.parent.mkdir(parents=True, exist_ok=True); consent_path.write_text(consent, encoding="utf-8")
        self.assertEqual(consent_path.read_text(encoding="utf-8"), consent)
        s = self._key(b"\r"); frames.append(self._snapshot())
        self._check_frame(s, 2, "Choose setup", ("Step 1 of 5", "Read-only checks"))
        s = self._key(b"j\r"); frames.append(self._snapshot())
        self._check_frame(s, 3, "Sessions and themes", ("Step 2 of 5", "Recommended (default)"))
        s = self._key(b"\r"); frames.append(self._snapshot())
        self._check_frame(s, 4, "Summary", ("Step 3 of 5", "THEMES - choose the mood"))
        s = self._key(b"\r"); frames.append(self._snapshot())
        self._check_frame(s, 5, "Ready", ("Step 4 of 5", "Will change:"))
        kind = "ascii" if ascii_only else "unicode"
        folder = GOLDEN / f"{cols}x{rows}-{kind}"
        for i, frame in enumerate(frames, 1):
            path = folder / f"step-{i}.txt"
            if os.environ.get("UPDATE_PTY_GOLDENS"):
                path.parent.mkdir(parents=True, exist_ok=True); path.write_text(frame, encoding="utf-8")
            self.assertTrue(path.exists(), f"missing {path}")
            self.assertEqual(path.read_text(encoding="utf-8"), frame, str(path))

    def test_visible_wizard_snapshots_at_all_requested_sizes_and_encodings(self):
        for rows, cols in ((24,80),(30,100),(40,120)):
            for ascii_only in (False,True):
                with self.subTest(rows=rows, cols=cols, ascii=ascii_only): self._flow(rows,cols,ascii_only)

    def test_blackarch_arch_and_fedora_hardware_report_variants(self):
        for fixture in ("blackarch.json", "arch-vanilla.json", "fedora.json"):
            for bluetooth, nvidia in ((False,False),(True,False),(False,True),(True,True)):
                with self.subTest(fixture=fixture,bluetooth=bluetooth,nvidia=nvidia):
                    self._start_app(24,80,False,fixture,bluetooth,nvidia)
                    self._key(b"\r\rj\r")
                    session=self._key(b"j" * 15, quiet=.5)
                    self.assertEqual("Bluetooth support" in session, bluetooth, session)
                    summary=self._key(b"\r")
                    self.assertEqual("hardware flags only" in summary, nvidia, summary)

    def _start_aux(self, rows, cols, ascii_only, view):
        env=self._terminal(rows,cols,ascii_only)
        if view == "progress":
            body="ui._progress(stdscr, 3, 8, 'Configure session files', ['latest step log'], False)"
        else:
            body="ui._done_screen(stdscr, 'state/install-manifest.txt', 'state/session.json', ui.default_plan(), ['.config/hypr/hyprland.lua.bak.timestamp'])"
        code=("import curses, sys; sys.path.insert(0,sys.argv[1]); import install_ui as ui; "
              f"curses.wrapper(lambda stdscr: {body})")
        self.proc=subprocess.Popen([sys.executable,"-c",code,str(ROOT)],stdin=self.slave,
                                   stdout=self.slave,stderr=self.slave,cwd=ROOT,env=env,close_fds=True)
        os.close(self.slave);self.slave=-1
        return self._read(.5)

    def test_progress_and_done_real_terminal_snapshots(self):
        for rows,cols in ((24,80),(30,100),(40,120)):
            for ascii_only in (False,True):
                for view in ("progress","done"):
                    with self.subTest(rows=rows,cols=cols,ascii=ascii_only,view=view):
                        screen=self._start_aux(rows,cols,ascii_only,view)
                        name="Progress" if view=="progress" else "Done"
                        self.assertIn(f"Step 5 of 5 - {name}",screen)
                        self.assertNotIn("\\x1b",screen);self.assertNotIn("^[",screen)
                        self.assertLessEqual(max(map(len,screen.splitlines())),cols)
                        flavor="ascii" if ascii_only else "unicode"
                        path=GOLDEN/f"{cols}x{rows}-{flavor}"/f"{view}.txt"
                        if os.environ.get("UPDATE_PTY_GOLDENS"):
                            path.parent.mkdir(parents=True,exist_ok=True);path.write_text(screen,encoding="utf-8")
                        self.assertEqual(path.read_text(encoding="utf-8"),screen,str(path))
                        self._key(b"l" if view=="progress" else b"\\r")

    def test_pty_live_resize_redraws_without_losing_current_step(self):
        for rows,cols in ((24,80),(30,100),(40,120)):
            for ascii_only in (False,True):
                with self.subTest(start=(rows,cols),ascii=ascii_only):
                    self._start_app(rows,cols,ascii_only)
                    before=self._key(b"\r\r")
                    self._check_frame(before,2,"Choose setup")
                    new_rows,new_cols=((30,100) if cols==80 else (40,120))
                    fcntl.ioctl(self.master,termios.TIOCSWINSZ,struct.pack("HHHH",new_rows,new_cols,0,0))
                    self.screen.resize(new_rows,new_cols)
                    os.kill(self.proc.pid,signal.SIGWINCH)
                    screen=self._read(.3)
                    self._check_frame(screen,2,"Choose setup")
                    flavor="ascii" if ascii_only else "unicode"
                    path=GOLDEN/f"{new_cols}x{new_rows}-{flavor}"/f"resize-from-{cols}x{rows}.txt"
                    if os.environ.get("UPDATE_PTY_GOLDENS"):
                        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(screen,encoding="utf-8")
                    self.assertEqual(path.read_text(encoding="utf-8"),screen,str(path))

    def tearDown(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait()
        for fd in (self.master,self.slave):
            if fd>=0:
                try: os.close(fd)
                except OSError: pass

if __name__ == "__main__": unittest.main()

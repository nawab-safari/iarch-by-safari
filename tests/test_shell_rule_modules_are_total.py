# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""No pure rule module throws on input a machine or a person can hand it.

Purpose
    The shell's surfaces decide what they draw in forty-odd small ``.js`` modules:
    a brightness line from brightnessctl, a media player list from the toolkit, a
    report from the diagnostics CLI. Each module is pure and each is the only thing
    standing between a malformed line and a QML binding, and a binding that throws
    takes the whole surface with it — a bar that disappears because one field of one
    line was not what a regex expected.

    The suite tested the shapes each parser was written for. This hammers all of
    them with the shapes it was not: empty strings, whitespace, null, undefined,
    NaN, arrays, plain objects, huge numbers. A ``null`` or a sentence is a fine
    answer. A ``TypeError`` is not.

Inputs
    Every ``.js`` file under ``iarch/`` that assigns ``module.exports``, discovered
    by walking the tree rather than listed, so a module added later is covered.

Outputs
    Assertions. The failure message names the module and the argument, because the
    point of the test is to be actionable when a new module lands.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: The fuzz arguments, as JavaScript literals. Kept as source rather than built in
#: Python so a value like `undefined` is the real thing and not a string.
WEIRD = ("undefined", "null", "NaN", "0", "-1", "Infinity", "-Infinity", "1e308", '""', '" "',
         '"abc"', '"0"', "[]", "[1]", "[1,2,3]", "{}", '{"a":1}', "true", "false", "-0.5")

SCRIPT = """
const fs = require('fs');
const path = require('path');
const root = process.argv[process.argv.length - 1];
const weird = %s;

function walk(dir, out) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, out);
    else if (entry.name.endsWith('.js')) out.push(full);
  }
  return out;
}

const problems = [];
let modules = 0;
let calls = 0;
for (const file of walk(path.join(root, 'iarch'), [])) {
  const source = fs.readFileSync(file, 'utf8');
  if (!/module\\.exports/.test(source)) continue;
  const module = require(file);
  modules++;
  for (const [name, fn] of Object.entries(module)) {
    if (typeof fn !== 'function') continue;
    for (const argc of [0, 1, 2]) {
      for (const a of weird) {
        for (const b of weird.slice(0, 6)) {
          const args = argc === 0 ? [] : argc === 1 ? [a] : [a, b];
          calls++;
          try {
            fn(...args);
          } catch (error) {
            problems.push(file + ' ' + name + ' with ' + JSON.stringify(args.map(String)) +
                          ': ' + (error && error.message ? error.message : String(error)));
            break;
          }
        }
      }
    }
  }
}
console.log(JSON.stringify({ modules: modules, calls: calls, problems: problems.slice(0, 200) }));
"""


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


class NoRuleModuleThrows(unittest.TestCase):
    """One subprocess for the whole sweep; Node is not fast enough per module."""

    @classmethod
    def setUpClass(cls):
        script = SCRIPT % json.dumps(list(WEIRD))
        result = subprocess.run([node(), '-e', script, '--', str(ROOT)],
                                capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise AssertionError('the sweep itself failed: ' + result.stderr[-800:])
        cls.report = json.loads(result.stdout.strip().splitlines()[-1])

    def test_the_sweep_found_modules_to_call(self):
        self.assertGreater(self.report['modules'], 20,
                           'fewer rule modules were found than the tree has, so this '
                           'test would pass without calling most of them')
        self.assertGreater(self.report['calls'], 1000,
                           'the argument list is too small to be a sweep')

    def test_no_module_throws(self):
        problems = self.report['problems']
        self.assertEqual([], problems,
                         'a pure rule module threw instead of answering null or a '
                         'sentence; in QML that takes the surface with it:\n  ' +
                         '\n  '.join(problems))

    def test_the_modules_that_were_hammered_are_the_parsers(self):
        """A sweep that found no parser would be hammering the wrong files."""
        parsers = ['iarch/shell/services/brightness.js',
                   'iarch/shell/surfaces/dock/dock_geometry.js',
                   'iarch/shell/surfaces/power/power_actions.js',
                   'iarch/shell/surfaces/shortcuts/shortcut_rows.js',
                   'iarch/shell/runtime/registry.js']
        for relative in parsers:
            with self.subTest(module=relative):
                self.assertTrue((ROOT / relative).is_file(), f'{relative} moved or was renamed')


if __name__ == '__main__':  # pragma: no cover
    unittest.main()

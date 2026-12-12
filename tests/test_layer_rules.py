# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Layer rules generated from the pack, for every surface the shell creates.

Purpose
    Part 3 asks for layer rules for every shell namespace generated from the active
    pack, with the syntax verified for the installed Hyprland version. Hyprland
    ignores an unknown layer-rule effect with a warning nobody reads, so the
    failure this module guards is a rule that is emitted, looks right, and does
    nothing.

Inputs
    `iarch/cli/gen_layer_rules_lua.py`, `data/schemas/theme-pack-hypr.schema.json`,
    `data/design/tokens.json` (the effect vocabulary Hyprland honours) and
    `services/SurfaceHost.qml` (the surfaces that actually exist).

Outputs
    Assertions. The one worth keeping compares the generated namespaces against the
    surfaces the shell instantiates: a surface added without a rule is a surface
    without its frost, and nothing else would notice.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.cli import gen_layer_rules_lua as gen  # noqa: E402

try:
    import jsonschema
except ImportError:  # pragma: no cover - the suite skips rather than lies
    jsonschema = None

TOKENS = json.loads((ROOT / 'data/design/tokens.json').read_text(encoding='utf-8'))
EFFECTS = TOKENS['hyprland']['layer_rule_effects']
SCHEMA = json.loads((ROOT / 'data/schemas/theme-pack-hypr.schema.json').read_text(encoding='utf-8'))
PACK = json.loads((ROOT / 'data/themes/dynamic-reference/hypr.json').read_text(encoding='utf-8'))
SURFACES = gen.shell_surfaces(gen.SURFACE_HOST.read_text(encoding='utf-8'))


class EverySurfaceTheShellCreatesIsAccountedFor(unittest.TestCase):
    def test_the_surface_list_comes_from_the_tree_and_is_not_empty(self):
        self.assertGreaterEqual(len(SURFACES), 6, SURFACES)
        self.assertIn('bar', SURFACES)
        self.assertIn('dock', SURFACES)

    def test_every_surface_gets_a_rule_in_the_reference_pack(self):
        """A surface with no rule is a surface with no frost, and nothing else sees it."""
        self.assertEqual([], gen.missing(SURFACES, PACK))

    def test_the_namespace_is_built_the_way_the_shell_builds_it(self):
        window = (ROOT / 'iarch/shell/services/SurfaceWindow.qml').read_text(encoding='utf-8')
        self.assertIn('"ishell-"', window)
        self.assertEqual('ishell-bar', gen.namespace_for('bar'))

    def test_a_surface_added_tomorrow_is_reported_missing(self):
        self.assertEqual(['ishell-new-surface'], gen.missing(['new-surface'], PACK))


class OnlyEffectsHyprlandHonoursAreAccepted(unittest.TestCase):
    def test_the_vocabulary_is_the_recorded_one(self):
        self.assertEqual(set(EFFECTS), set(TOKENS['hyprland']['layer_rule_effects']))
        for effect in ('blur', 'ignore_alpha', 'xray', 'dim_around', 'no_screen_share'):
            with self.subTest(effect=effect):
                self.assertIn(effect, EFFECTS)

    def test_an_invented_effect_is_refused_in_words(self):
        pack = {'layer_rules': [{'namespace': 'ishell-bar', 'effects': {'glow': True}}]}
        problems = gen.validate(pack, EFFECTS)
        self.assertEqual(1, len(problems))
        self.assertIn('glow', problems[0])
        self.assertIn('layer-rule effects', problems[0])

    def test_a_wrongly_typed_effect_is_refused(self):
        for effects, expected in (({'blur': 'yes'}, 'true or false'),
                                  ({'ignore_alpha': 'a bit'}, 'number'),
                                  ({'animation': 3}, 'string')):
            with self.subTest(effects=effects):
                pack = {'layer_rules': [{'namespace': 'x', 'effects': effects}]}
                self.assertIn(expected, ' '.join(gen.validate(pack, EFFECTS)))

    def test_two_rules_for_one_namespace_are_refused(self):
        pack = {'layer_rules': [{'namespace': 'ishell-bar', 'effects': {'blur': True}},
                                {'namespace': 'ishell-bar', 'effects': {'xray': True}}]}
        self.assertIn('two rules', ' '.join(gen.validate(pack, EFFECTS)))

    def test_an_empty_effect_set_is_refused(self):
        pack = {'layer_rules': [{'namespace': 'ishell-bar', 'effects': {}}]}
        self.assertIn('no effects', ' '.join(gen.validate(pack, EFFECTS)))


class ThePackSchemaAgreesWithTheGenerator(unittest.TestCase):
    def setUp(self):
        if jsonschema is None:
            self.skipTest('jsonschema is not installed')

    def test_the_reference_pack_validates(self):
        jsonschema.validate(PACK, SCHEMA)

    def test_the_schema_refuses_an_effect_the_generator_refuses(self):
        bad = dict(PACK)
        bad['layer_rules'] = [{'namespace': 'ishell-bar', 'effects': {'glow': True}}]
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(bad, SCHEMA)

    def test_layer_rules_are_not_required_so_older_packs_stay_valid(self):
        self.assertNotIn('layer_rules', SCHEMA['required'])
        older = {k: v for k, v in PACK.items() if k != 'layer_rules'}
        jsonschema.validate(older, SCHEMA)


class TheGeneratedModuleSaysWhatItMeans(unittest.TestCase):
    def render(self):
        return gen.render(PACK, SURFACES, EFFECTS, 'data/themes/dynamic-reference/hypr.json')

    def test_one_rule_per_pack_entry_and_one_match_each(self):
        text = self.render()
        self.assertEqual(len(PACK['layer_rules']), text.count('hl.layer_rule('))
        self.assertEqual(len(PACK['layer_rules']), text.count('match = { namespace ='))

    def test_booleans_numbers_and_strings_are_emitted_as_the_right_literals(self):
        pack = {'layer_rules': [{'namespace': 'ishell-bar',
                                 'effects': {'blur': True, 'ignore_alpha': 0.05,
                                             'animation': 'slide', 'order': 3}}]}
        text = gen.render(pack, SURFACES, EFFECTS, 'test')
        self.assertIn('blur = true', text)
        self.assertIn('ignore_alpha = 0.05', text)
        self.assertIn('animation = "slide"', text)
        self.assertIn('order = 3', text)

    def test_effects_are_sorted_so_reordering_the_pack_rewrites_nothing(self):
        first = {'layer_rules': [{'namespace': 'ishell-bar',
                                  'effects': {'blur': True, 'xray': True}}]}
        second = {'layer_rules': [{'namespace': 'ishell-bar',
                                   'effects': {'xray': True, 'blur': True}}]}
        self.assertEqual(gen.render(first, SURFACES, EFFECTS, 't'),
                         gen.render(second, SURFACES, EFFECTS, 't'))

    def test_the_written_file_matches_a_fresh_render_when_it_exists(self):
        """The output is a runtime file, like generated/theme.lua, so it need not exist.

        What must always hold is that `--check` agrees with a fresh render: that is
        the gate the theme apply runs, and a stale file there is a session using the
        previous pack's frost.
        """
        if not gen.OUTPUT.is_file():
            self.skipTest('the runtime file has not been written on this machine')
        self.assertEqual(self.render(), gen.OUTPUT.read_text(encoding='utf-8'))

    def test_a_bad_pack_raises_rather_than_emitting(self):
        with self.assertRaises(ValueError):
            gen.render({'layer_rules': [{'namespace': 'x', 'effects': {'glow': True}}]},
                       SURFACES, EFFECTS, 't')


if __name__ == '__main__':
    unittest.main()


class TheCallShapeIsTheOneHyprlandAccepts(unittest.TestCase):
    """One table, with `name` inside it -- not a name followed by a table.

    ``hlLayerRule`` in Hyprland v0.57.2's ``LuaBindingsConfigRules.cpp`` opens with

        if (!lua_istable(L, 1)) { self->addError("hl.layer_rule: argument must be a table"); return 0; }

    and then reads ``name``, ``enabled`` and ``match`` out of that table. The generator
    emitted ``hl.layer_rule("iarch-ishell-bar", {...})`` for a release: a string first
    argument, refused four times on a session, every rule dropped, and every surface
    left without its frost. Every test passed, because the file was valid Lua and the
    effects were the right effects. This class asserts the argument, not the syntax.
    """

    def render(self):
        return gen.render(PACK, SURFACES, EFFECTS, 'data/themes/dynamic-reference/hypr.json')

    def test_no_call_passes_a_positional_name(self):
        text = self.render()
        self.assertNotIn('hl.layer_rule("', text,
                         'hlLayerRule refuses a string first argument: "argument must be a table"')
        self.assertNotIn("hl.layer_rule('", text)

    def test_every_call_opens_a_table_and_puts_the_name_inside_it(self):
        text = self.render()
        opens = text.count('hl.layer_rule({')
        self.assertEqual(len(PACK['layer_rules']), opens,
                         'one table argument per rule, and no separate name argument')
        self.assertEqual(opens, len(re.findall(r'^\s+name = ', text, re.M)),
                         'every rule needs exactly one `name =` field inside its table')

    def test_the_shipped_module_has_the_same_shape(self):
        shipped = ROOT / '.config' / 'hypr' / 'generated' / 'layer_rules.lua'
        if not shipped.is_file():
            self.skipTest('the generated module is not in this checkout')
        text = shipped.read_text(encoding='utf-8')
        self.assertNotIn('hl.layer_rule("', text)
        self.assertEqual(text.count('hl.layer_rule({'),
                         len(re.findall(r'^\s+name = ', text, re.M)))

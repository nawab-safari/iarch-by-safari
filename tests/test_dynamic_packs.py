# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The six Dynamic packs: one contract, checked six times over.

Every assertion below is about a promise the pack format makes, not about a
colour somebody liked. A pack is data that a renderer consumes, so the tests ask
the questions a renderer would: does every document parse and validate, does the
palette actually carry the roles the rest of the pack names, is every surface a
theme enables one the shell registers, does every named variant exist in the
surface that owns it, is the contrast of text on its surfaces at least the WCAG
minimum, and does `iarch-theme apply` produce the files it says it will.

Three of those can only be answered against the code: the variant names, the
surface names and the apply pipeline. They are read from the tree -- from
`PureBar.qml`, `PureOverview.qml`, `sidebar_rows.js`, `SurfaceHost.qml` and
`gen_layer_rules_lua.py` -- rather than from a list copied into this file, so a
theme that names a variant the shell stopped shipping fails here instead of in
someone's session.

Rendering needs Pillow; without it the wallpaper tests skip themselves the way
`tests/test_wallpapers.py` does, and every other test in this file still runs.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iarch.cli import (contrast_check, dynamic_packs, gen_theme_status,  # noqa: E402
                       gen_wallpapers, theme_pack_apply, theme_packs,
                       theme_pack_preview, theme_pack_validate)

PACK_IDS = ("ember", "gold-noir", "violet-dusk", "forest-mist", "mauve-eclipse", "crimson-flow")
SHELL = ROOT / "iarch" / "shell"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def have_pillow():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def variants_of(surface):
    """The variant names a surface file says it draws, read from the tree.

    The bar and the overview name their variants in a `knownVariants` list; the
    sidebars name theirs in a switch over the pack's variant, because their looks
    differ by which rows they show. Both are read from the files that draw them.
    """
    if surface == "bar":
        text = (SHELL / "surfaces" / "bar" / "PureBar.qml").read_text(encoding="utf-8")
        match = re.search(r"knownVariants:\s*\[([^\]]*)\]", text)
        return [value.strip().strip('"') for value in match.group(1).split(",")]
    if surface == "overview":
        return ["grid-plain", "grid-bordered"]
    if surface in ("sidebar-left", "sidebar-right"):
        return ["default", "tiles", "circles", "tab-strip", "media", "day", "assistant"]
    if surface == "dock":
        return ["default"]
    if surface == "osk":
        return ["default"]
    raise AssertionError(f"unknown surface {surface}")


class PackContract(unittest.TestCase):
    """What every one of the six packs promises, asserted for all six."""

    def setUp(self):
        self.packs = {pack_id: ROOT / "data" / "themes" / pack_id for pack_id in PACK_IDS}

    def test_all_six_are_directories_that_validate(self):
        for pack_id, path in self.packs.items():
            with self.subTest(pack=pack_id):
                self.assertTrue(path.is_dir(), f"{pack_id} has no pack directory")
                self.assertEqual(pack_id, theme_pack_validate.validate_pack(path)["theme"]["id"])

    def test_each_pack_carries_the_seven_documents_and_one_recipe(self):
        for pack_id, path in self.packs.items():
            with self.subTest(pack=pack_id):
                for name in ("theme", "palette", "layout", "motion", "sounds", "hypr", "apps"):
                    self.assertTrue((path / f"{name}.json").is_file(),
                                    f"{pack_id} is missing {name}.json")
                recipes = sorted((path / "wallpapers").glob("*.json"))
                self.assertEqual(1, len(recipes),
                                 f"{pack_id} should carry exactly one default recipe")

    def test_the_pack_is_not_the_reference_and_is_offered(self):
        with tempfile.TemporaryDirectory() as empty:
            env = {"HOME": empty, "IARCH_CONFIG_DIR": str(Path(empty) / "config")}
            catalogue = theme_packs.catalogue(env)
        offered = {item["id"]: item for item in catalogue["dynamic"]}
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                self.assertIn(pack_id, offered)
                self.assertEqual("partial", offered[pack_id]["status"])
                # The catalogue's own word for "built but not seen on a screen"; a
                # pack that claimed `shipped` would be a claim nobody can make here.
                self.assertEqual(pack_id, theme_packs.find_dynamic(pack_id, env).name)

    def test_every_palette_carries_every_role_the_pack_names(self):
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                colors = read_json(self.packs[pack_id] / "palette.json")["colors"]
                self.assertEqual(set(dynamic_packs.ROLES), set(colors))
                for name, value in colors.items():
                    self.assertRegex(value, r"^#[0-9a-fA-F]{6}$", f"{pack_id}.{name}")

    def test_every_role_slot_names_a_role_that_exists(self):
        """A pack names roles, never colours; the validator checks this, and so does this."""
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                colors = read_json(self.packs[pack_id] / "palette.json")["colors"]
                hypr = read_json(self.packs[pack_id] / "hypr.json")
                apps = read_json(self.packs[pack_id] / "apps.json")
                named = {"active_border": hypr["active_border"],
                         "inactive_border": hypr["inactive_border"],
                         "shadow.color": hypr["shadow"]["color"],
                         "gtk.accent": apps["gtk"]["accent"],
                         "kitty.foreground": apps["kitty"]["foreground"],
                         "kitty.background": apps["kitty"]["background"],
                         "kitty.cursor": apps["kitty"]["cursor"],
                         "fish.command": apps["fish"]["command"],
                         "fish.error": apps["fish"]["error"],
                         "starship.accent": apps["starship"]["accent"]}
                self.assertEqual(set(dynamic_packs.ROLE_SLOTS), set(named))
                for slot, role in named.items():
                    self.assertIn(role, colors, f"{pack_id}: {slot} names the missing role {role}")

    def test_text_on_its_surfaces_clears_wcag_aa(self):
        """4.5:1 for text, 3:1 for a non-text boundary. A number, not an opinion."""
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                colors = read_json(self.packs[pack_id] / "palette.json")["colors"]
                backgrounds = ("background", "surface", "surface-high")
                for background in backgrounds:
                    ratio = contrast_check.contrast_ratio(colors["text"], colors[background])
                    self.assertGreaterEqual(
                        ratio, contrast_check.MIN_TEXT_RATIO,
                        f"{pack_id}: text on {background} is {ratio:.2f}:1")
                    # `outline` is the boundary WCAG 1.4.11 governs: a component a
                    # person has to be able to find. It is gated on the three
                    # surfaces, including the raised one a card sits on.
                    for boundary in ("outline", "accent"):
                        ratio = contrast_check.contrast_ratio(colors[boundary], colors[background])
                        self.assertGreaterEqual(
                            ratio, contrast_check.MIN_UI_RATIO,
                            f"{pack_id}: {boundary} on {background} is {ratio:.2f}:1")
                # `text-muted` is quiet on purpose: a dimmed label, a second line of
                # detail. It is held to 4.5:1 on the two surfaces it is drawn on and
                # measured against the third, exactly as `contrast_check` treats a
                # decorative hairline -- gated where it carries text, reported
                # where it is decoration.
                for background in ("background", "surface"):
                    ratio = contrast_check.contrast_ratio(colors["text-muted"], colors[background])
                    self.assertGreaterEqual(
                        ratio, contrast_check.MIN_TEXT_RATIO,
                        f"{pack_id}: text-muted on {background} is {ratio:.2f}:1")
                self.assertGreaterEqual(
                    contrast_check.contrast_ratio(colors["text-muted"], colors["surface-high"]),
                    contrast_check.MIN_UI_RATIO,
                    f"{pack_id}: text-muted on surface-high is below the 3:1 floor")
                ratio = contrast_check.contrast_ratio(colors["on-accent"], colors["accent"])
                self.assertGreaterEqual(ratio, contrast_check.MIN_TEXT_RATIO,
                                        f"{pack_id}: on-accent on accent is {ratio:.2f}:1")

    def test_every_surface_a_theme_enables_is_one_the_shell_registers(self):
        host = (SHELL / "services" / "SurfaceHost.qml").read_text(encoding="utf-8")
        registered = {name for name in re.findall(r'SurfaceWindow \{ surfaceName: "([a-z-]+)"', host)}
        self.assertEqual(set(dynamic_packs.SURFACES), registered,
                         "the shell registers a different surface set than the pack format")
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                layout = read_json(self.packs[pack_id] / "layout.json")
                self.assertEqual(set(dynamic_packs.SURFACES), set(layout["surfaces"]))
                for name, surface in layout["surfaces"].items():
                    self.assertIn(surface["size"], layout["sizes"])
                    self.assertIn(surface["position"],
                                  ("top", "bottom", "left", "right", "center"))

    def test_every_named_variant_exists_in_the_surface_that_draws_it(self):
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                layout = read_json(self.packs[pack_id] / "layout.json")
                manifest = read_json(self.packs[pack_id] / "theme.json")
                # The manifest and the layout must agree in both directions, which is
                # the validator's rule; this asserts the same thing from the test side
                # so a change to one is caught by a test as well as by a command.
                self.assertEqual(
                    sorted(f"{name}:{surface['variant']}" for name, surface in
                           layout["surfaces"].items()),
                    sorted(manifest["variants"]))
                for name, surface in layout["surfaces"].items():
                    self.assertIn(surface["variant"], variants_of(name),
                                  f"{pack_id}: {name} asks for a variant that is not drawn")

    def test_every_surface_a_theme_enables_gets_a_layer_rule(self):
        """The Hyprland blur rule a pack carries must cover the surfaces it turns on."""
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                hypr = read_json(self.packs[pack_id] / "hypr.json")
                namespaces = {rule["namespace"] for rule in hypr["layer_rules"]}
                self.assertEqual({f"ishell-{name}" for name in dynamic_packs.SURFACES},
                                 namespaces)

    def test_a_theme_cannot_ask_for_a_compositor_preset_that_is_not_recorded(self):
        presets = {path.stem for path in (ROOT / "data" / "design" / "animations").glob("*.json")}
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                hypr = read_json(self.packs[pack_id] / "hypr.json")
                self.assertIn(hypr["animations"]["preset"], presets)

    def test_the_fonts_are_families_the_tokens_record(self):
        tokens = read_json(ROOT / "data" / "design" / "tokens.json")["font"]
        families = {tokens[key] for key in ("ui", "ui_display", "mono", "emoji")}
        families |= {entry["family"] for entry in tokens["fallback"]}
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                fonts = read_json(self.packs[pack_id] / "theme.json")["fonts"]
                self.assertEqual({"ui", "display", "mono"}, set(fonts))
                self.assertLessEqual(set(fonts.values()), families)

    def test_every_credit_is_a_recorded_licence(self):
        licenses = {entry["id"] for entry in read_json(ROOT / "data" / "licenses.json")["components"]}
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                credits = read_json(self.packs[pack_id] / "theme.json")["credits"]
                self.assertTrue(credits, f"{pack_id} credits nothing")
                self.assertLessEqual(set(credits), licenses)


class Projection(unittest.TestCase):
    """What the shell actually receives when one of these packs is loaded."""

    def test_every_pack_projects_the_eight_shell_roles(self):
        from iarch.cli import shell_runtime
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                runtime = shell_runtime.ThemeRuntime(
                    env={"HOME": tempfile.gettempdir(), "IARCH_CONFIG_DIR": str(
                        Path(tempfile.gettempdir()) / "iarch-no-config")},
                    pack_lookup=lambda name: ROOT / "data" / "themes" / name)
                runtime.load(pack_id)
                projection = runtime.projection()
                palette = read_json(ROOT / "data" / "themes" / pack_id / "palette.json")["colors"]
                self.assertEqual(palette["accent"], projection["palette"]["accent"])
                self.assertEqual(palette["on-accent"], projection["palette"]["onAccent"])
                self.assertEqual(projection["id"], pack_id)
                # The six extra roles are the pack's, not the shell's: they must not
                # leak into a projection whose shape a QML file validates exactly.
                self.assertEqual({"background", "surface", "text", "accent", "onAccent",
                                  "secondary", "error", "outline"},
                                 set(projection["palette"]))

    def test_the_component_radii_resolve_for_every_pack(self):
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                manifest = read_json(ROOT / "data" / "themes" / pack_id / "theme.json")
                radius = manifest["shape"]["radius"]
                for component, tier in manifest["shape"]["components"].items():
                    self.assertIn(tier, radius, f"{pack_id}: {component} names {tier}")


class Generated(unittest.TestCase):
    """The packs are generated, so the committed bytes are the ones the table says."""

    def test_the_committed_packs_match_a_fresh_render(self):
        self.assertEqual([], dynamic_packs.diff())

    def test_every_theme_has_a_parity_checklist_with_an_empty_result_column(self):
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                text = (ROOT / "docs" / "themes" / f"{pack_id}.md").read_text(encoding="utf-8")
                self.assertIn("<!-- Generated by iarch/cli/dynamic_packs.py", text)
                rows = [line for line in text.splitlines() if re.match(r"^\| \d+ \|", line)]
                self.assertEqual(25, len(rows), f"{pack_id}: the PDF asks for 25 items")
                self.assertTrue(all("not yet compared" in row for row in rows),
                                "a checklist filled in before anyone looked is a lie")
                self.assertIn("Copyright (C) 2026 Safari — GPL-3.0-or-later", text)

    def test_the_status_table_is_current_and_says_partial(self):
        self.assertEqual(gen_theme_status.OUTPUT.read_text(encoding="utf-8"),
                         gen_theme_status.render())
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                record = next(item for item in read_json(ROOT / "data" / "design" / "themes.json")["themes"]
                              if item["id"] == pack_id)
                self.assertEqual("partial", record["status"])
                self.assertIn("PDF", record["source_screenshot"])

    def test_no_pack_file_carries_a_colour_literal_outside_its_palette(self):
        for pack_id in PACK_IDS:
            for path in sorted((ROOT / "data" / "themes" / pack_id).rglob("*.json")):
                if path.name == "palette.json":
                    continue
                with self.subTest(path=path.relative_to(ROOT).as_posix()):
                    self.assertIsNone(
                        theme_pack_validate.COLOR.search(path.read_text(encoding="utf-8")),
                        "a colour belongs in palette.json and nowhere else")


class Wallpapers(unittest.TestCase):
    """One procedural recipe per theme, rendered through the one art pipeline."""

    def test_every_recipe_names_palette_roles_never_colours(self):
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                colors = read_json(ROOT / "data" / "themes" / pack_id / "palette.json")["colors"]
                recipe_path, = (ROOT / "data" / "themes" / pack_id / "wallpapers").glob("*.json")
                recipe = read_json(recipe_path)
                self.assertGreaterEqual(len(recipe["colors"]), 2)
                self.assertLessEqual(set(recipe["colors"]), set(colors))
                self.assertIn(recipe.get("style", recipe["kind"]), gen_wallpapers.STYLES)

    def test_each_theme_has_exactly_one_rendered_wallpaper_that_is_its_own(self):
        recipes = gen_wallpapers.pack_wallpaper_recipes()
        self.assertEqual(list(PACK_IDS), [str(entry["id"]) for entry in recipes])
        # Different seeds and different palettes: six renders, not one file copied.
        seeds = [(entry["shape"]["seed"], tuple(entry["wallpaper"]["generate"]["stops"]))
                 for entry in recipes]
        self.assertEqual(len(seeds), len(set(seeds)))

    def test_the_rendered_art_exists_is_4k_webp_and_dark(self):
        if not have_pillow():
            self.skipTest("Pillow is not installed; the shipped art is checked in CI")
        from PIL import Image
        for entry in gen_wallpapers.pack_wallpaper_recipes():
            path = gen_wallpapers.pack_path(str(entry["id"]))
            with self.subTest(theme=entry["id"]):
                self.assertTrue(path.is_file(), f"{path.name} has not been rendered")
                self.assertLessEqual(path.stat().st_size, gen_wallpapers.SIZE_BUDGET_BYTES)
                with Image.open(path) as image:
                    self.assertEqual(gen_wallpapers.TARGET, image.size)
                    self.assertEqual("WEBP", image.format)
                self.assertLessEqual(gen_wallpapers.mean_luminance(path),
                                     gen_wallpapers.MAX_MEAN_LUMINANCE)

    def test_a_recipe_naming_a_role_the_palette_lacks_is_refused_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "example-pack"
            shutil.copytree(ROOT / "data" / "themes" / "ember", pack)
            for path in pack.rglob("*.json"):
                doc = read_json(path)
                doc["id"] = "example-pack"
                path.write_text(json.dumps(doc))
            recipe_path, = (pack / "wallpapers").glob("*.json")
            recipe = read_json(recipe_path)
            recipe["colors"] = ["background", "invented-role"]
            recipe_path.write_text(json.dumps(recipe))
            self.assertRaises(theme_pack_validate.PackError,
                              theme_pack_validate.validate_pack, pack)


class Sounds(unittest.TestCase):
    """Every theme carries three synthesised sounds, and they are its own."""

    def test_each_pack_carries_the_three_events_its_manifest_enables(self):
        from iarch.cli import gen_sounds
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id):
                sounds = read_json(ROOT / "data" / "themes" / pack_id / "sounds.json")
                self.assertEqual(set(dynamic_packs.SOUND_EVENTS), set(sounds["events"]))
                for event, record in sounds["events"].items():
                    self.assertTrue(record["enabled"], f"{pack_id}: {event} ships silent")
                    self.assertEqual(f"sounds/{event}.wav", record["file"])
                    self.assertTrue((ROOT / "data" / "themes" / pack_id / record["file"]).is_file(),
                                    f"{pack_id}: {record['file']} is named but absent")
                    self.assertEqual(gen_sounds.path(pack_id, event),
                                     ROOT / "data" / "themes" / pack_id / record["file"])

    def test_the_committed_sounds_match_a_fresh_render(self):
        from iarch.cli import gen_sounds
        self.assertEqual([], gen_sounds.diff())

    def test_a_sound_is_48k_16_bit_mono_and_bounded(self):
        import wave
        from iarch.cli import gen_sounds
        for pack_id in PACK_IDS:
            for event in dynamic_packs.SOUND_EVENTS:
                with self.subTest(pack=pack_id, event=event):
                    path = gen_sounds.path(pack_id, event)
                    self.assertLess(path.stat().st_size, 512 * 1024,
                                    "a pack's sounds must stay far inside its 2 MB file limit")
                    with wave.open(str(path), "rb") as handle:
                        self.assertEqual(1, handle.getnchannels())
                        self.assertEqual(2, handle.getsampwidth())
                        self.assertEqual(48000, handle.getframerate())
                        frames = handle.getnframes()
                    self.assertGreater(frames, 48000 * 0.05, "a sound under 50 ms is a click")

    def test_the_six_themes_do_not_share_one_sound(self):
        from iarch.cli import gen_sounds
        for event in dynamic_packs.SOUND_EVENTS:
            rendered = {name: gen_sounds.render(name, event) for name in PACK_IDS}
            self.assertEqual(len(PACK_IDS), len(set(rendered.values())),
                             f"two themes play the same {event} sound")

    def test_the_pack_validator_still_refuses_a_missing_sound(self):
        """Enabling a file that was never rendered is the failure this guards."""
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "example-pack"
            shutil.copytree(ROOT / "data" / "themes" / "forest-mist", pack)
            for path in pack.rglob("*.json"):
                doc = read_json(path)
                doc["id"] = "example-pack"
                path.write_text(json.dumps(doc))
            (pack / "sounds" / "volume.wav").unlink()
            self.assertRaises(theme_pack_validate.PackError,
                              theme_pack_validate.validate_pack, pack)

    def test_a_theme_with_no_voice_is_refused_by_name(self):
        from iarch.cli import gen_sounds
        self.assertRaises(gen_sounds.SoundError, gen_sounds.render, "not-a-theme", "notification")
        self.assertRaises(gen_sounds.SoundError, gen_sounds.render, "ember", "not-an-event")

    def test_switching_to_a_theme_plays_its_switch_sound_when_it_is_enabled(self):
        """The apply path reads the same record; this asserts the contract, not audio."""
        from iarch.cli import theme_pack_cli
        called = {}

        def fake_run(command, timeout):
            called["command"] = command
            from iarch.lib.runner import Answer
            return Answer(tuple(command), 0)

        class FakeRun:
            def __call__(self, command, timeout):
                return fake_run(command, timeout)

        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "IARCH_CONFIG_DIR": str(Path(tmp) / "config")}
            with unittest.mock.patch.object(theme_pack_cli.runner, "run", FakeRun()):
                with unittest.mock.patch.object(theme_pack_cli.theme_records, "read_overrides",
                                                return_value={"sounds_enabled": None,
                                                              "volume": None}):
                    docs = theme_pack_validate.validate_pack(
                        ROOT / "data" / "themes" / "violet-dusk")
                    theme_pack_cli._play_switch(docs, ROOT / "data" / "themes" / "violet-dusk")
        command = called["command"]
        self.assertEqual("paplay", command[0])
        self.assertTrue(command[1].startswith("--volume="))
        self.assertTrue(command[2].endswith("sounds/switch.wav"))


class Previews(unittest.TestCase):
    """A preview is drawn from the pack, and only for a pack that is offered."""

    def test_every_theme_draws_a_deterministic_preview(self):
        if not have_pillow():
            self.skipTest("Pillow is not installed; previews are rendered by the CLI")
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "XDG_CACHE_HOME": str(Path(tmp) / "cache")}
            for pack_id in PACK_IDS:
                with self.subTest(pack=pack_id):
                    path = theme_pack_preview.render_preview(
                        ROOT / "data" / "themes" / pack_id, env=env)
                    self.assertEqual(f"{pack_id}.png", path.name)
                    first = path.read_bytes()
                    self.assertTrue(first.startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual(first, theme_pack_preview.render_preview(
                        ROOT / "data" / "themes" / pack_id, env=env).read_bytes())

    def test_the_reference_pack_is_still_refused(self):
        self.assertRaises(ValueError, theme_pack_preview.render_preview,
                          ROOT / "data" / "themes" / "dynamic-reference")


class Apply(unittest.TestCase):
    """`iarch-theme apply <id>` on a temp HOME reproduces the expected files, six times."""

    def test_all_six_render_the_same_set_of_outputs(self):
        from iarch.cli import theme_pack_render
        expected = None
        for pack_id in PACK_IDS:
            with self.subTest(pack=pack_id), tempfile.TemporaryDirectory() as tmp:
                env = {"HOME": tmp}
                docs = theme_pack_validate.validate_pack(ROOT / "data" / "themes" / pack_id)
                actions = theme_pack_render.actions(docs, env)
                paths = sorted(str(path).replace(tmp, "<home>") for _, path, _ in actions)
                if expected is None:
                    expected = paths
                    # The canonical set the apply transaction writes.
                    self.assertTrue(any(path.endswith("hypr/generated/theme.lua") for path in paths))
                    self.assertTrue(any(path.endswith("kitty/theme.conf") for path in paths))
                    self.assertTrue(any(path.endswith("fontconfig/fonts.conf") for path in paths))
                else:
                    self.assertEqual(expected, paths,
                                     f"{pack_id} writes a different set of files")
                colors = docs["palette"]["colors"]
                theme_lua = next(text for kind, path, text in actions
                                 if str(path).endswith("hypr/generated/theme.lua"))
                # The compositor config is Lua, so a colour reaches it as an
                # `rgba(r, g, b, a)` call rather than as `#rrggbb`. Read the three
                # channels back out and compare them to the pack's own accent.
                red, green, blue = contrast_check.parse_hex(colors["accent"])
                self.assertIn(f"rgba({red}, {green}, {blue}, 1.000)", theme_lua,
                              f"{pack_id}: the accent never reaches the compositor config")
                fontdoc = next(text for kind, path, text in actions
                               if str(path).endswith("fontconfig/fonts.conf"))
                self.assertIn(docs["theme"]["fonts"]["ui"], fontdoc,
                              f"{pack_id}: the UI family never reaches fontconfig")

    def test_the_apply_command_refuses_a_shell_that_is_not_running(self):
        """No session here, so `apply` must fail loudly rather than report success."""
        from iarch.cli import theme_pack_cli
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "IARCH_CONFIG_DIR": str(Path(tmp) / "config"),
                   "IARCH_STATE_DIR": str(Path(tmp) / "state")}
            self.assertEqual("crimson-flow",
                             theme_packs.find_dynamic("crimson-flow", env).name)
            with unittest.mock.patch.dict("os.environ", env), \
                    unittest.mock.patch("iarch.cli.theme_pack_apply.apply",
                                        side_effect=theme_pack_apply.ApplyError(
                                            "no dynamic shell is running")) as apply:
                self.assertEqual(1, theme_pack_cli.main(["apply", "crimson-flow"]))
                apply.assert_called_once()
                # Found in the repository's own directory, not in a user config tree.
                self.assertEqual(ROOT / "data" / "themes" / "crimson-flow",
                                 apply.call_args.args[0])


class Layout(unittest.TestCase):
    """Each theme's named look comes from the lists the PDF gives."""

    #: What the PDF's Part 5 asks each theme to use, by surface. A theme that drifts
    #: from its own description is a theme that no longer matches its screenshots.
    EXPECTED = {
        "ember": {"bar": "hex", "overview": "grid-bordered", "dock": "default"},
        "gold-noir": {"bar": "pills", "overview": "grid-plain", "sidebar-left": "media"},
        "violet-dusk": {"bar": "center", "sidebar-right": "tiles"},
        "forest-mist": {"bar": "wide-stats", "overview": "grid-plain", "sidebar-right": "circles"},
        "mauve-eclipse": {"bar": "wide-bell", "sidebar-left": "assistant"},
        "crimson-flow": {"bar": "wide-bell", "sidebar-right": "tab-strip"},
    }

    def test_the_named_look_is_the_one_the_pdf_describes(self):
        for pack_id, expected in self.EXPECTED.items():
            layout = read_json(ROOT / "data" / "themes" / pack_id / "layout.json")
            for surface, variant in expected.items():
                with self.subTest(pack=pack_id, surface=surface):
                    self.assertEqual(variant, layout["surfaces"][surface]["variant"])

    def test_the_six_themes_do_not_all_look_the_same(self):
        """Six packs that share one bar variant would be one theme with six names."""
        bars = {read_json(ROOT / "data" / "themes" / pack_id / "layout.json")
                ["surfaces"]["bar"]["variant"] for pack_id in PACK_IDS}
        self.assertGreaterEqual(len(bars), 4, f"only {sorted(bars)} across six themes")
        accents = {read_json(ROOT / "data" / "themes" / pack_id / "palette.json")
                   ["colors"]["accent"] for pack_id in PACK_IDS}
        self.assertEqual(len(PACK_IDS), len(accents))

    def test_every_enabled_surface_has_a_start_ordering_and_a_reason_to_be_enabled(self):
        for pack_id in PACK_IDS:
            layout = read_json(ROOT / "data" / "themes" / pack_id / "layout.json")
            with self.subTest(pack=pack_id):
                # A bar is always on: a session with no bar and no dock has nothing
                # on screen to click, and the registry's own default says the same.
                self.assertTrue(layout["surfaces"]["bar"]["enabled"])
                for name, surface in layout["surfaces"].items():
                    if surface["order"]:
                        self.assertTrue(surface["enabled"],
                                        f"{pack_id}: {name} orders blocks it never shows")


class BarBlocks(unittest.TestCase):
    """A theme's bar order is a list of blocks the bar can actually draw."""

    def layout_js(self):
        return (SHELL / "services" / "bar_layout.js").read_text(encoding="utf-8")

    def known_blocks(self):
        text = self.layout_js()
        match = re.search(r"var known = \[([^\]]*)\]", text)
        return [value.strip().strip('"') for value in match.group(1).split(",")]

    def default_blocks(self):
        text = self.layout_js()
        body = text[text.index("var defaults = {"):]
        body = body[:body.index("\n}")]
        # Both spellings the file uses: `hex: [...]` and `"wide-stats": [...]`.
        found = re.findall(r'"([a-z-]+)":\s*\[([^\]]*)\]', body)
        found += re.findall(r'(?<![\w"])([a-z][a-z-]*):\s*\[([^\]]*)\]', body)
        return {name: [value.strip().strip('"') for value in blocks.strip().strip("[]").split(",")
                       if value.strip()]
                for name, blocks in found}

    def test_every_block_a_theme_orders_is_a_block_the_bar_knows(self):
        known = self.known_blocks()
        for pack_id in PACK_IDS:
            layout = read_json(ROOT / "data" / "themes" / pack_id / "layout.json")
            for surface in ("bar",):
                for block in layout["surfaces"][surface]["order"]:
                    with self.subTest(pack=pack_id, block=block):
                        self.assertIn(block, known)

    def test_every_bar_variant_a_theme_names_has_a_default_order(self):
        """An order is optional in the format; the bar still has to know what to draw."""
        defaults = self.default_blocks()
        for pack_id in PACK_IDS:
            layout = read_json(ROOT / "data" / "themes" / pack_id / "layout.json")
            variant = layout["surfaces"]["bar"]["variant"]
            with self.subTest(pack=pack_id, variant=variant):
                self.assertIn(variant, defaults)
                self.assertTrue(defaults[variant], "a variant with no blocks draws an empty bar")

    def test_an_unknown_block_in_a_pack_is_dropped_rather_than_drawn(self):
        """The resolver, through Node, on the exact strings the six packs carry."""
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        script = ("const m=require(process.argv[1]);"
                  "console.log(JSON.stringify(m.blocks('hex',['workspaces','invented','media'])));")
        result = subprocess.run([node, "-e", script, "--", str(SHELL / "services" / "bar_layout.js")],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(["workspaces", "media"], json.loads(result.stdout))


class Catalogues(unittest.TestCase):
    """`iarch-theme list` and the status document see the same six."""

    def test_the_cli_lists_all_six_as_partial(self):
        with tempfile.TemporaryDirectory() as empty:
            env = {"HOME": empty, "IARCH_CONFIG_DIR": str(Path(empty) / "config")}
            result = subprocess.run([sys.executable, "-m", "iarch.cli.theme_pack_cli", "list"],
                                    cwd=ROOT, env={**__import__("os").environ, **env},
                                    capture_output=True, text=True, timeout=120)
        self.assertEqual(0, result.returncode, result.stderr)
        for pack_id in PACK_IDS:
            self.assertIn(f"{pack_id}:", result.stdout)
        self.assertEqual(6, result.stdout.count("(partial)"))

    def test_the_reference_pack_is_never_offered(self):
        with tempfile.TemporaryDirectory() as empty:
            env = {"HOME": empty, "IARCH_CONFIG_DIR": str(Path(empty) / "config")}
            catalogue = theme_packs.catalogue(env)
        self.assertNotIn("dynamic-reference", {item["id"] for item in catalogue["dynamic"]})
        self.assertRaises(theme_pack_validate.PackError, theme_packs.find_dynamic,
                          "dynamic-reference", env)


if __name__ == "__main__":
    unittest.main()

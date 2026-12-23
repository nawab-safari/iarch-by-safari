# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Data, generation and safe shell-template regression tests."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class ShellCustomization(unittest.TestCase):
    def test_completion_artifact_is_current(self):
        subprocess.run([sys.executable, str(ROOT/'scripts/generate-shell-completions.py'), '--check'], check=True)
        for cli in ('iarch-look','iarch-theme','iarch-doctor','iarch-keybinds'):
            artifact=ROOT/f'data/templates/fish/completions/{cli}.fish'
            self.assertTrue(artifact.is_file(),cli)
            self.assertIn(f'complete -c {cli}',artifact.read_text())
    def test_cheat_sheet_artifact_is_current(self):
        subprocess.run([sys.executable, str(ROOT/'scripts/generate-shell-cheatsheet.py'), '--check'], check=True)
    def test_prompt_records_and_ascii_samples(self):
        data=json.loads((ROOT/'data/shell/prompt-presets.json').read_text())
        self.assertEqual({'classic','minimal','git-aware','informative','compact-icons','pure-fish'}, set(data['presets']))
        for key in ('classic','minimal','git-aware','informative','compact-icons'):
            for feature in ('$username','$hostname','$directory','$git_branch','$git_status','$nodejs','$python','$rust','$golang','$cmd_duration','$battery','$character'):
                self.assertIn(feature,data['presets'][key]['format'],key)
        self.assertTrue(all(data['presets'][key]['right_format'] for key in ('classic','minimal','git-aware','informative','compact-icons')))
        self.assertTrue(data['modules']['hostname']['ssh_only'])
        self.assertEqual(3,data['modules']['directory']['truncation_length'])
        spec=importlib.util.spec_from_file_location('samples', ROOT/'scripts/iarch-prompt-samples.py')
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        self.assertTrue(all(ord(c)<128 for c in mod.render(True)))
        from unittest.mock import patch
        with patch.object(mod,'nerd_font_available',return_value=False):
            self.assertIn('ASCII fallback',mod.render())
        with patch.object(mod,'nerd_font_available',return_value=True):
            self.assertIn('Nerd Font detected',mod.render())
        from types import SimpleNamespace
        with patch.object(mod.shutil,'which',return_value='/usr/bin/fc-match'), patch.object(mod.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='JetBrainsMono Nerd Font')) as probe:
            self.assertTrue(mod.nerd_font_available())
            self.assertEqual(['fc-match','-f','%{family}','JetBrains Mono'],probe.call_args.args[0])
            self.assertEqual(2,probe.call_args.kwargs['timeout'])
        self.assertIn('Pure Fish fallback', mod.render(True))
    def test_existing_starship_toml_parses(self):
        with (ROOT/'.config/starship.toml').open('rb') as stream: tomllib.load(stream)
    def test_bash_include_has_starship_fallback_and_history_safety(self):
        template=(ROOT/'data/templates/bash/shell.bash.in').read_text()
        self.assertIn('starship init bash',template)
        self.assertIn('accent=\'{{ palette.accent }}\'',template)
        self.assertIn('HISTCONTROL=ignoreboth',template)
        self.assertIn('histappend',template)
        self.assertIn('builtin cd -- "$1"',template)
        sys.path.insert(0, str(ROOT/'iarch/settings-app'))
        from iarch_settings.look.engine import Engine
        from iarch_settings.look.record import effective
        with tempfile.TemporaryDirectory() as home:
            files=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch').render_outputs('bash',effective(Path(home)))
            rendered=next(data for path,data,_ in files)
            result=subprocess.run(['bash','-n'],input=rendered,text=False,capture_output=True)
            self.assertEqual(0,result.returncode,result.stderr.decode())
    def test_templates_have_no_startup_network_calls(self):
        for base in (ROOT/'data/templates/fish', ROOT/'data/templates/bash'):
            for path in base.rglob('*'):
                if path.is_file() and path.suffix in ('.in','.fish'):
                    self.assertNotRegex(path.read_text(), r'\b(curl|wget|http[s]?://)\b')
    def test_every_starship_preset_renders_valid_toml(self):
        for preset in ('classic','minimal','git-aware','informative','compact-icons'):
            result=subprocess.run([sys.executable,str(ROOT/'scripts/render-starship-preset.py'),preset],check=True,capture_output=True,text=True)
            rendered=tomllib.loads(result.stdout)
            self.assertIn('format',rendered)
            self.assertEqual('iarch',rendered['palette'])
            self.assertIn('accent',rendered['palettes']['iarch'])
        pure=subprocess.run([sys.executable,str(ROOT/'scripts/render-starship-preset.py'),'pure-fish'],check=True,capture_output=True,text=True)
        self.assertIn('Pure Fish',pure.stdout)
        ascii_sample=subprocess.run([sys.executable,str(ROOT/'scripts/render-starship-preset.py'),'git-aware','--ascii'],check=True,capture_output=True,text=True)
        self.assertNotIn('',ascii_sample.stdout)
    def test_manifest_version_gate_compares_numeric_triplets(self):
        sys.path.insert(0, str(ROOT/'iarch/settings-app'))
        from iarch_settings.look.engine import Engine
        from unittest.mock import patch
        class Result:
            returncode=0; stdout='kitty 0.52.0'; stderr=''
        engine=Engine(ROOT,ROOT,ROOT/'tmp-state',runner=lambda *a,**k: Result())
        with patch('iarch_settings.look.engine.shutil.which',return_value='/usr/bin/kitty'):
            self.assertTrue(engine._version_supported('kitty','0.51.1'))
        class OldResult(Result): stdout='kitty 0.9.0'
        engine.runner=lambda *a,**k: OldResult()
        with patch('iarch_settings.look.engine.shutil.which',return_value='/usr/bin/kitty'):
            self.assertFalse(engine._version_supported('kitty','0.51.1'))
    def test_long_command_notifications_include_command_and_exit_code_argv(self):
        template=(ROOT/'data/templates/fish/events.fish.in').read_text()
        self.assertIn('iArch by Safari',template)
        self.assertIn('fselect and cdir require fzf',template)
        self.assertIn('functions -e __iarch_shell_greeting',template)
        self.assertIn('set -l exit_code $status',template)
        self.assertIn('set -l completed_command "$argv[1]"',template)
        self.assertIn('"Command finished (exit $exit_code)" "$preview"',template)
        self.assertIn('hyprctl activewindow -j',template)
        self.assertIn('test "$active_class" = kitty -o "$active_class" = iarch-dropdown',template)
        self.assertIn('"long_command_seconds": 30', (ROOT/'data/settings.default.json').read_text())
    def test_fish_user_bindings_cover_requested_navigation_without_clipboard_keys(self):
        template=(ROOT/'data/templates/fish/bindings.fish.in').read_text()
        for binding in ('history-pager','fselect','cdir','edit_command_buffer','forward-word'):
            self.assertIn(binding,template)
        self.assertNotIn('\\cv',template)
        self.assertNotIn('\\cx',template.split('bind --user \\cg',1)[0])
    def test_fish_helper_functions_are_bounded_and_confirmation_gated(self):
        template=(ROOT/'data/templates/fish/functions.fish.in').read_text()
        for name in ('mkcd','bak','up','ports','psg','serve','fselect','cdir','colors','fkill'):
            self.assertIn('function '+name+' ',template)
        self.assertIn('--bind 127.0.0.1',template)
        self.assertIn('Terminate PID',template)
        self.assertIn('Usage: up [LEVELS]',template)
        self.assertIn('test -e "$backup"',template)
        self.assertIn('-le 1000',template)
        self.assertIn('python3 -m http.server --bind 127.0.0.1',template)
        self.assertIn("--preview 'bat -n --color=always -- {}'",template)
    def test_optional_shell_integrations_are_off_by_default_and_detect_tools(self):
        record=json.loads((ROOT/'data/settings.default.json').read_text())['shell']
        for name in ('zoxide','atuin','direnv'):
            self.assertFalse(record[name])
        template=(ROOT/'data/templates/fish/integrations.fish.in').read_text()
        for name,tool in (('zoxide','zoxide'),('atuin','atuin'),('direnv','direnv')):
            self.assertIn(f'test "$__iarch_{name}" = 1; and type -q {tool}',template)
            self.assertIn(f'{tool} init fish | source' if name != 'direnv' else 'direnv hook fish | source',template)
    def test_fish_abbreviation_template_covers_requested_groups(self):
        template=(ROOT/'data/templates/fish/abbrs.fish.in').read_text()
        for abbreviation in ('gs=', 'gd=', 'gl=', 'gp=', 'gc=', 'gco=',
                             'pi=', 'pr=', 'pu=', 'pq=', 'sc=', 'scu=', 'jc=',
                             "'..=", "'...=", 'v=', 'it=', 'ik=', 'id=', 'il='):
            self.assertIn(abbreviation,template)
        self.assertIn('abbr --query $name; or abbr --add --global $name $expansion',template)
    def test_look_template_exports_palette_file_colors_without_overriding_users(self):
        sys.path.insert(0, str(ROOT/'iarch/settings-app'))
        from iarch_settings.look.engine import Engine
        from iarch_settings.look.record import effective
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch')
            files={path.name:data.decode() for path,data,_ in engine.render_outputs('fish',effective(Path(home)))}
        look=files['90-iarch-look.fish']
        self.assertIn('set -q LS_COLORS; or set -gx LS_COLORS',look)
        self.assertIn('set -q EZA_COLORS; or set -gx EZA_COLORS',look)
        self.assertIn('38;2;$__iarch_accent_rgb',look)
        for color in ('fish_color_search_match','fish_pager_color_prefix','fish_pager_color_completion','fish_pager_color_description','fish_pager_color_progress','fish_pager_color_selected_background'):
            self.assertIn('set -g '+color,look)
        self.assertIn('string replace -a',look)
    def test_fish_settings_are_rendered_from_schema_defaults(self):
        sys.path.insert(0, str(ROOT/'iarch/settings-app'))
        from iarch_settings.look.engine import Engine
        from iarch_settings.look.record import effective
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch')
            files={path.name:data.decode() for path,data,_ in engine.render_outputs('fish',effective(Path(home)))}
        settings=files['00-iarch-shell-settings.fish']
        self.assertIn('set -g __iarch_abbreviations 1',settings)
        self.assertIn('set -g __iarch_vi_mode 0',settings)
        self.assertIn('set -g __iarch_long_command_notifications 0',settings)
        self.assertIn('set -g __iarch_long_command_seconds 30',settings)
        self.assertIn('set -g __iarch_greeting_prompts 1',settings)
        self.assertIn('set -g __iarch_greeting_prompt_count 0',settings)

if __name__ == '__main__': unittest.main()

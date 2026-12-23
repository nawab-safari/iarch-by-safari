# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Kitty option registry, generated include and shared-look regression tests."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'iarch/settings-app'))
from iarch_settings.look.engine import Engine
from iarch_settings.look.record import effective

class KittyTerminal(unittest.TestCase):
    def test_config_directives_match_pinned_upstream_registry(self):
        subprocess.run([sys.executable,str(ROOT/'scripts/check-kitty-options.py')],check=True)
    def test_keybindings_do_not_collide_with_global_map(self):
        subprocess.run([sys.executable,str(ROOT/'scripts/check-kitty-keybinds.py')],check=True)
    def test_generated_key_cheat_sheet_has_no_drift(self):
        subprocess.run([sys.executable,str(ROOT/'scripts/generate-kitty-cheatsheet.py'),'--check'],check=True)
    def test_remote_helper_requires_private_user_socket_and_builds_allowlisted_argv(self):
        import os, socket
        sys.path.insert(0,str(ROOT))
        from iarch.cli import iarch_kitty_remote as remote
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory,0o700)
            path=Path(directory)/'kitty.sock'
            server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);server.bind(str(path));os.chmod(path,0o600)
            env={'XDG_RUNTIME_DIR':directory,'KITTY_LISTEN_ON':'unix:'+str(path)}
            target=remote.socket_target(env)
            argv=remote.command_for('font-size','12.5',target,'/usr/bin/kitten')
            self.assertEqual(['/usr/bin/kitten','@','--to',target,'set-font-size','12.5'],argv)
            colors=Path(directory)/'iarch'/'colors.conf';colors.parent.mkdir();colors.write_text('background #000000\\n')
            recolor=remote.command_for('recolor',str(colors),target,'/usr/bin/kitten')
            self.assertEqual(['/usr/bin/kitten','@','--to',target,'set-colors','--all',str(colors.resolve())],recolor)
            with self.assertRaises(remote.RemoteError): remote.command_for('arbitrary','x',target,'kitty')
            server.close()
    def test_render_outputs_are_modular_and_colors_come_from_look(self):
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch')
            outputs=engine.render_outputs('kitty',effective(Path(home)))
        files={p.name:data.decode() for p,data,_ in outputs}
        self.assertEqual({'kitty.conf','iarch.conf','fonts.conf','window.conf','tabs.conf','layouts.conf','keys.conf','mouse.conf','behavior.conf','colors.conf','shell-integration.conf','dev.conf','monitor.conf','scrollback_pager.py'},set(files))
        self.assertIn('include iarch/iarch.conf',files['kitty.conf'])
        self.assertIn('include fonts.conf',files['iarch.conf'])
        self.assertIn(effective(Path('/nonexistent'))['palette']['accent'],files['colors.conf'])
        self.assertIn('listen_on unix:${XDG_RUNTIME_DIR}/iarch-kitty-',files['shell-integration.conf'])
    def test_classic_theme_terminal_style_is_read_from_preset_data(self):
        import json
        with tempfile.TemporaryDirectory() as home:
            home=Path(home);settings=home/'.config/iarch/settings.json';settings.parent.mkdir(parents=True)
            settings.write_text(json.dumps({'theme':{'colour_preset':'mono-ice'}}))
            engine=Engine(ROOT,home,home/'.local/state/iarch')
            outputs={p.name:data.decode() for p,data,_ in engine.render_outputs('kitty',effective(home))}
            self.assertIn('background_opacity 0.98',outputs['window.conf'])
            self.assertIn('window_padding_width 8',outputs['window.conf'])
    def test_dynamic_theme_terminal_style_is_read_from_pack_data(self):
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch')
            look=effective(Path(home));look['apps']['kitty']='ember'
            outputs={p.name:data.decode() for p,data,_ in engine.render_outputs('kitty',look)}
            self.assertIn('background_opacity 0.9',outputs['window.conf'])
            self.assertIn('tab_bar_style powerline',outputs['tabs.conf'])
    def test_classic_theme_apply_projects_terminal_opacity_to_compositor(self):
        import json
        sys.path.insert(0,str(ROOT))
        from iarch.cli import session_theme
        pack=json.loads((ROOT/'data/themes/forest-night.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as directory:
            config=Path(directory)/'.config';(config/'iarch').mkdir(parents=True)
            settings=config/'iarch'/'settings.json'
            settings.write_text(json.dumps({'terminal':{'style_preset':'custom','opacity':0.83}}))
            env={'HOME':directory,'XDG_CONFIG_HOME':str(config)}
            actions=session_theme._build_actions(pack,config,env,game_mode_override=False)
            theme=next(text for kind,path,text in actions if path.name=='theme.lua')
            self.assertIn('class = "^(kitty|iarch-dropdown)$"',theme)
            self.assertIn('opacity = 0.83',theme)
            settings.write_text(json.dumps({'theme':{'colour_preset':'mono-ice'},'terminal':{'style_preset':'theme'}}))
            actions=session_theme._build_actions(pack,config,env,game_mode_override=False)
            theme=next(text for kind,path,text in actions if path.name=='theme.lua')
            self.assertIn('opacity = 0.98',theme)
    def test_dynamic_theme_projects_kitty_opacity_to_compositor(self):
        import json
        sys.path.insert(0,str(ROOT))
        from iarch.cli.theme_pack_render import actions
        pack=ROOT/'data/themes/ember'
        docs={name:json.loads((pack/f'{name}.json').read_text(encoding='utf-8'))
              for name in ('theme','palette','hypr','apps','layout')}
        rendered=actions(docs,{'HOME':'/tmp/part3-test','XDG_CONFIG_HOME':'/tmp/part3-test/.config'})
        theme=next(text for kind,path,text in rendered if path.name=='theme.lua')
        self.assertIn('class = "^(kitty|iarch-dropdown)$"',theme)
        self.assertIn('opacity = 0.9',theme)
    def test_dropdown_launch_moves_single_class_to_named_special_workspace(self):
        from unittest.mock import patch
        from iarch.cli import kitty_dropdown
        clients=iter(['[]', '[{"class":"iarch-dropdown","address":"0xabc"}]'])
        calls=[]
        def runner(argv,**kwargs):
            calls.append(argv)
            text=next(clients) if argv[1:3]==['-j','clients'] else ''
            return subprocess.CompletedProcess(argv,0,stdout=text,stderr='')
        popens=[]
        with patch('iarch.cli.kitty_dropdown.shutil.which',side_effect=lambda name,path=None:{'hyprctl':'/usr/bin/hyprctl','kitty':'/usr/bin/kitty'}.get(name)):
            kitty_dropdown.run(env={'PATH':'/usr/bin'},runner=runner,popen=lambda argv,**kw:popens.append((argv,kw)),wait_seconds=0)
        self.assertEqual(['/usr/bin/kitty','--class','iarch-dropdown'],popens[0][0])
        self.assertEqual(3,len(calls[-2]))
        self.assertIn('hl.dsp.window.move',calls[-2][2])
        self.assertIn('workspace = "special:iarch-dropdown"',calls[-2][2])
        self.assertIn('window = "class:iarch-dropdown"',calls[-2][2])
        self.assertEqual('/usr/bin/hyprctl',calls[-1][0])
        self.assertIn('hl.dsp.workspace.toggle_special("iarch-dropdown")',calls[-1][2])
    def test_existing_dropdown_is_toggled_without_spawning_a_second_terminal(self):
        from unittest.mock import patch
        from iarch.cli import kitty_dropdown
        calls=[]
        def runner(argv,**kwargs):
            calls.append(argv)
            text='[{"class":"iarch-dropdown","address":"0xabc"}]' if argv[1:3]==['-j','clients'] else ''
            return subprocess.CompletedProcess(argv,0,stdout=text,stderr='')
        with patch('iarch.cli.kitty_dropdown.shutil.which',side_effect=lambda name,path=None:{'hyprctl':'/usr/bin/hyprctl','kitty':'/usr/bin/kitty'}.get(name)):
            kitty_dropdown.run(env={'PATH':'/usr/bin'},runner=runner,popen=lambda *a,**k:self.fail('duplicate Kitty launch'))
        self.assertEqual(2,len(calls))
        self.assertEqual('/usr/bin/hyprctl',calls[-1][0])
        self.assertIn('hl.dsp.workspace.toggle_special("iarch-dropdown")',calls[-1][2])
    def test_user_kitty_config_is_preserved_outside_marker(self):
        with tempfile.TemporaryDirectory() as home:
            kitty=Path(home)/'.config/kitty/kitty.conf';kitty.parent.mkdir(parents=True);kitty.write_text('font_size 13\n# personal line\n')
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch')
            target, data=engine.render_app('kitty',effective(Path(home)))
            self.assertEqual(kitty,target)
            self.assertIn('font_size 13\n# personal line\n',data.decode())
    def test_old_kitty_is_safely_skipped_without_writes(self):
        from unittest.mock import patch
        class Old:
            returncode=0;stdout='kitty 0.50.0';stderr=''
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.local/state/iarch',runner=lambda *a,**k:Old())
            with patch('iarch_settings.look.engine.shutil.which',return_value='/usr/bin/kitty'):
                result=engine.apply(['kitty'],effective(Path(home)),dry_run=True)
            self.assertTrue(any('below 0.51.1' in line or 'unknown or below 0.51.1' in line for line in result))
            self.assertFalse((Path(home)/'.config/kitty/kitty.conf').exists())
    def test_live_recolor_uses_fake_runner_and_argument_array(self):
        import os, socket
        from unittest.mock import patch
        sys.path.insert(0,str(ROOT))
        from iarch.cli import iarch_kitty_remote as remote
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory,0o700);sock=Path(directory)/'kitty.sock'
            server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);server.bind(str(sock));os.chmod(sock,0o600)
            cfg=Path(directory)/'kitty'/'iarch'/'colors.conf';cfg.parent.mkdir(parents=True);cfg.write_text('background #000000\\n')
            env={'XDG_RUNTIME_DIR':directory,'KITTY_LISTEN_ON':'unix:'+str(sock)};calls=[]
            class Result: returncode=0;stdout='';stderr=''
            with patch('iarch.cli.iarch_kitty_remote.shutil.which',return_value='/usr/bin/kitten'):
                remote.run('recolor',str(cfg),env=env,runner=lambda argv,**kwargs:(calls.append((argv,kwargs)) or Result()))
            self.assertEqual('/usr/bin/kitten',calls[0][0][0]);self.assertNotIn('shell',calls[0][1])
            self.assertIn('set-colors',calls[0][0]);server.close()
    def test_version_gate_rejects_unknown_and_old_versions(self):
        from unittest.mock import patch
        class Result:
            returncode=0;stderr=''
            stdout='kitty 0.51.1'
        with tempfile.TemporaryDirectory() as home:
            engine=Engine(ROOT,Path(home),Path(home)/'.state',runner=lambda *a,**k:Result())
            with patch('iarch_settings.look.engine.shutil.which',return_value='/usr/bin/kitty'):
                self.assertTrue(engine._version_supported('kitty','0.51.1'))
                Result.stdout='kitty 0.9.0'
                self.assertFalse(engine._version_supported('kitty','0.51.1'))

if __name__=='__main__': unittest.main()

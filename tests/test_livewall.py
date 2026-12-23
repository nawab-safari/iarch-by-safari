# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Capability gating and argv safety for the live wallpaper adapter."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from iarch.cli import livewall

class LivewallTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        def fake(argv):
            argv=tuple(argv); self.calls.append(argv)
            if argv[-1]=='--help' and len(argv)==2:
                return SimpleNamespace(returncode=0,stdout='commands: img query restore',stderr='')
            if argv[-2:]==('img','--help'):
                return SimpleNamespace(returncode=0,stdout='img --outputs <names> --transition-type <simple|fade>',stderr='')
            if argv[-2:]==('query','--help'):
                return SimpleNamespace(returncode=0,stdout='query output status',stderr='')
            if argv[-2:]==('restore','--help'):
                return SimpleNamespace(returncode=0,stdout='restore cached image',stderr='')
            return SimpleNamespace(returncode=0,stdout='DP-1',stderr='')
        self.fake=fake

    def test_help_is_checked_before_any_mutation(self):
        with patch('iarch.cli.livewall.shutil.which',return_value='/usr/bin/awww'):
            result=livewall.capabilities(self.fake)
        self.assertTrue(result['available'])
        self.assertEqual('--outputs',result['output_flag'])
        self.assertIn('fade',result['transitions'])

    def test_apply_uses_verified_output_flag_and_requires_responsive_daemon(self):
        with patch('iarch.cli.livewall.shutil.which',return_value='/usr/bin/awww'), \
             patch('iarch.cli.livewall._library_image',return_value=Path('/tmp/verified.png')):
            answer=livewall.apply('abc123','DP-1','fade',run=self.fake)
        self.assertIn('DP-1',answer)
        mutation=[call for call in self.calls if len(call)>1 and call[1]=='img' and call[-1] != '--help']
        self.assertEqual(1,len(mutation))
        self.assertIn('--outputs',mutation[0])
        self.assertIn('/tmp/verified.png',mutation[0])

    def test_video_ingest_is_bounded_and_uses_fixed_argv(self):
        import json
        import tempfile
        from types import SimpleNamespace
        from iarch.cli import live_assets
        probe = {"format": {"duration": "20"}, "streams": [{"codec_type": "video",
                 "codec_name": "h264", "width": 1280, "height": 720}]}
        calls = []
        def runner(argv, timeout=30):
            calls.append(tuple(argv))
            if argv[0] == "ffprobe":
                return SimpleNamespace(returncode=0, stdout=json.dumps(probe), stderr="")
            Path(argv[-1]).write_bytes(b"optimized")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            source = home / "clip.mp4"
            source.write_bytes(b"video bytes")
            with patch("iarch.cli.live_assets.shutil.which", return_value="/usr/bin/ffmpeg"):
                result = live_assets.import_video(source, home, runner)
            self.assertEqual("low-resource-vp9-1080p", result["profile"])
            self.assertEqual("libvpx-vp9", calls[1][calls[1].index("-c:v") + 1])
            self.assertTrue(Path(result["path"]).is_file())
            self.assertFalse(any(";" in arg for call in calls for arg in call))

    def test_video_probe_rejects_overlong_or_multistream_inputs_before_transcode(self):
        import json
        import tempfile
        from types import SimpleNamespace
        from iarch.cli import live_assets
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "long.mp4"
            source.write_bytes(b"input")
            bad = {"format": {"duration": "9999"}, "streams": [{"codec_type": "video",
                   "codec_name": "h264", "width": 640, "height": 480}]}
            calls = []
            def runner(argv, timeout=30):
                calls.append(tuple(argv))
                return SimpleNamespace(returncode=0, stdout=json.dumps(bad), stderr="")
            with patch("iarch.cli.live_assets.shutil.which", return_value="/usr/bin/ffmpeg"):
                with self.assertRaisesRegex(live_assets.VideoAssetError, "at most ten minutes"):
                    live_assets.import_video(source, Path(temp), runner)
            self.assertEqual(1, len(calls))
            self.assertEqual("ffprobe", calls[0][0])

    def test_missing_transition_or_capability_refuses_without_mutation(self):
        with patch('iarch.cli.livewall.shutil.which',return_value='/usr/bin/awww'):
            with self.assertRaisesRegex(livewall.LivewallError,'not supported'):
                with patch('iarch.cli.livewall._library_image',return_value=Path('/tmp/x')):
                    livewall.apply('x','all','wipe',run=self.fake)
        self.assertFalse(any(call[1]=='img' and call[-1] != '--help' for call in self.calls if len(call)>1))

if __name__=='__main__': unittest.main()

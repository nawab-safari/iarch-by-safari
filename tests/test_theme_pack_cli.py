# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Exercise public dynamic pack commands without a live compositor."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from iarch.cli import theme, theme_pack_archive, theme_pack_cli, theme_packs

ROOT = Path(__file__).resolve().parents[1]


class PackCliTests(unittest.TestCase):
    def test_list_json(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(theme_pack_cli.main(['list', '--json']), 0)
        self.assertEqual(set(json.loads(output.getvalue())), {'classic', 'dynamic'})

    def test_dynamic_apply_reaches_the_transaction_and_refuses_without_falling_back(self):
        """`ember` is an installed pack now, so the refusal moved one step later.

        This test used to assert `no installed dynamic pack: ember`, because ember
        was a status row and nothing else. Part 5 wrote the pack, so the id resolves;
        what still refuses is the transaction, which will not enable a second shell
        for somebody who has not asked for one. The assertion follows the refusal
        rather than the reason it used to give: applying must not silently fall back
        to the Classic renderer, and must not write anything.
        """
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
                'HOME': temp, 'IARCH_CONFIG_DIR': str(Path(temp) / 'config'),
                'IARCH_STATE_DIR': str(Path(temp) / 'state')}):
            with contextlib.redirect_stderr(io.StringIO()) as output:
                self.assertEqual(theme.main(['apply', 'ember']), 1)
            self.assertIn('explicit opt-in is required', output.getvalue())
            self.assertEqual([], list((Path(temp) / 'config').rglob('*')))

    def test_an_unknown_dynamic_id_is_still_refused_by_name(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
                'HOME': temp, 'IARCH_CONFIG_DIR': str(Path(temp) / 'config'),
                'IARCH_STATE_DIR': str(Path(temp) / 'state')}):
            with self.assertRaises(theme_packs.PackError) as caught:
                theme_packs.find_dynamic('not-a-theme')
        self.assertIn('no installed dynamic pack: not-a-theme', str(caught.exception))

    def test_recover_dispatches_from_main_cli(self):
        output = io.StringIO()
        transaction_id = 'a' * 32
        with patch('iarch.cli.theme_pack_apply.recover', return_value={'id': transaction_id, 'state': 'rolled_back'}) as recover:
            with contextlib.redirect_stdout(output):
                self.assertEqual(theme.main(['recover', transaction_id]), 0)
        recover.assert_called_once_with(transaction_id)
        self.assertEqual('rolled_back', json.loads(output.getvalue())['state'])

    def test_invalid_recovery_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'IARCH_STATE_DIR': temp}):
            with contextlib.redirect_stderr(io.StringIO()) as output:
                self.assertEqual(theme.main(['recover', '../other']), 1)
            self.assertIn('invalid transaction id', output.getvalue())

    def test_validate_reference(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(theme_pack_cli.main(['validate', str(ROOT / 'data/themes/dynamic-reference')]), 0)

    def test_import_refuses_reserved_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'pack.tar.gz'
            theme_pack_archive.export_pack(ROOT / 'data/themes/dynamic-reference', archive)
            with patch.dict(os.environ, {'IARCH_CONFIG_DIR': str(Path(temp) / 'config')}):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(theme_pack_cli.main(['import', str(archive)]), 1)
                self.assertFalse((Path(temp) / 'config/themes/dynamic-reference').exists())


if __name__ == '__main__':
    unittest.main()

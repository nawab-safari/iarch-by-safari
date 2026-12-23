# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Security regression coverage for bounded archive extraction."""
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from iarch.cli import iarch_extract


class SafeExtract(unittest.TestCase):
    def test_zip_extracts_to_new_sibling_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'sample.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('nested/file.txt', 'hello')
            target = iarch_extract.extract(archive, root)
            self.assertEqual('hello', (target / 'nested/file.txt').read_text())
            self.assertFalse((root / 'nested').exists())

    def test_zip_slip_is_rejected_without_writing_outside(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'escape.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('../outside.txt', 'bad')
            with self.assertRaises(iarch_extract.ExtractError):
                iarch_extract.extract(archive, root)
            self.assertFalse((root.parent / 'outside.txt').exists())
            self.assertFalse((root / 'escape').exists())

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'data.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('file', 'new')
            target = root / 'data'
            target.mkdir()
            (target / 'keep').write_text('user')
            with self.assertRaises(iarch_extract.ExtractError):
                iarch_extract.extract(archive, root)
            self.assertEqual('user', (target / 'keep').read_text())

    def test_symlink_entry_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'link.zip'
            info = zipfile.ZipInfo('link')
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr(info, '../target')
            with self.assertRaises(iarch_extract.ExtractError):
                iarch_extract.extract(archive, root)
            self.assertFalse((root / 'link').exists())

    def test_expanded_bytes_are_bounded(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'large.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('payload', '12345')
            with patch.object(iarch_extract, 'MAX_EXPANDED_BYTES', 4):
                with self.assertRaises(iarch_extract.ExtractError):
                    iarch_extract.extract(archive, root)
            self.assertFalse((root / 'large').exists())

    def test_absolute_and_dotdot_paths_are_rejected(self):
        for member in ('/tmp/escape', 'a/../../escape'):
            with self.subTest(member=member), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                archive = root / 'bad.zip'
                with zipfile.ZipFile(archive, 'w') as zf:
                    zf.writestr(member, 'bad')
                with self.assertRaises(iarch_extract.ExtractError):
                    iarch_extract.extract(archive, root)
                self.assertFalse((root / 'bad').exists())

    def test_unsupported_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'not-an-archive'
            archive.write_text('plain text')
            with self.assertRaises(iarch_extract.ExtractError):
                iarch_extract.extract(archive, root)


if __name__ == '__main__':
    unittest.main()

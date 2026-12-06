# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""`dbus_probe` against something that actually answers over a real socket.

Purpose
    ENG-05 in `docs/UNVERIFIED.md` said the two session-bus lookups in
    `iarch/lib/dbus_probe.py` had never been called: the sandbox has no bus daemon and no
    `dbus-send`, so the reply parsing was written against the specification. That row is
    too pessimistic about what a sandbox can do. The *daemon* is missing; the wire is not.

    This module answers two questions. First, whether the two method calls ARE what the
    specification says -- `GetNameOwner(s) -> s` and `GetConnectionUnixProcessID(s) -> u`
    -- by asking a bus that implements exactly those and comparing the bytes on the
    socket. Second, whether `dbus_probe`'s two parsers read those replies correctly, by
    handing it the reply a bus really sends rather than one written to match the parser.

    What this still cannot prove, and `ENG-05` keeps saying so: that the *real* daemon on
    an installed machine answers the same way under a session that has a notification
    server running, and that `dbus-send`'s own printed format matches the replies here.
    `dbus-send` prints `string ":1.42"` and `uint32 1234`; that formatting is the one step
    no bus can supply, so it stays listed.

Inputs
    `tests/support/dbus_bus.py`, which speaks the real wire protocol through dbus-next's
    marshaller, and `iarch/lib/dbus_probe.py`'s parser.

Outputs
    Assertions.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.lib import dbus_probe  # noqa: E402
from iarch.lib.runner import Answer  # noqa: E402

try:
    from tests.support import dbus_bus
    HAVE_WIRE = True
except ImportError:  # pragma: no cover - dbus-next is a test-only dependency
    HAVE_WIRE = False


def dbus_send_output(variant: str, value: str) -> str:
    """The shape `dbus-send --print-reply` prints a single return value in."""
    return ("method return time=1700000000.000000 sender=org.freedesktop.DBus "
            "-> :1.5 serial=2 reply_serial=1\n"
            f"   {variant} {value}\n")


@unittest.skipUnless(HAVE_WIRE, 'dbus-next is not installed, so no wire can be spoken')
class TheMethodsAreWhatTheSpecificationSays(unittest.TestCase):
    """The call shape and the reply shape, checked against a bus rather than a document."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.socket_path = Path(self.directory.name) / 'bus.sock'
        self.bus = dbus_bus.FakeBus(
            owners={dbus_probe.NOTIFICATION_BUS_NAME: ':1.42'},
            pids={':1.42': 1234})
        self.server = dbus_bus.start(self.socket_path, self.bus)
        self.addCleanup(self.server.shutdown)

    def test_get_name_owner_answers_a_string(self):
        reply = dbus_bus.call(self.socket_path, dbus_bus.GET_NAME_OWNER,
                              [dbus_probe.NOTIFICATION_BUS_NAME])
        self.assertEqual('s', reply.signature,
                         'GetNameOwner answers a string, per the specification')
        self.assertEqual([':1.42'], reply.body)

    def test_get_connection_pid_answers_a_uint32(self):
        reply = dbus_bus.call(self.socket_path, dbus_bus.GET_CONNECTION_PID, [':1.42'])
        self.assertEqual('u', reply.signature,
                         'GetConnectionUnixProcessID answers a uint32, per the specification')
        self.assertEqual([1234], reply.body)

    def test_the_argument_is_the_name_and_the_destination_is_the_bus(self):
        dbus_bus.call(self.socket_path, dbus_bus.GET_NAME_OWNER,
                      [dbus_probe.NOTIFICATION_BUS_NAME])
        member, arguments = self.bus.calls[-1]
        self.assertEqual('GetNameOwner', member)
        self.assertEqual([dbus_probe.NOTIFICATION_BUS_NAME], arguments,
                         'the method takes the well-known name, not a unique one')

    def test_a_name_nobody_holds_is_an_error_not_an_empty_string(self):
        reply = dbus_bus.call(self.socket_path, dbus_bus.GET_NAME_OWNER,
                              ['org.example.Nobody'])
        self.assertEqual('org.freedesktop.DBus.Error.NameHasNoOwner', reply.error_name)
        # An error reply carries the *message* as a string, not a return value: the
        # signature is `s` and the body is the complaint. This is what makes a probe that
        # looks only for a unique name safe -- there is no unique name in an error, so
        # the pattern does not match -- but a probe that treated a zero-length body as
        # "nobody owns it" would be reading the wrong field.
        self.assertEqual('s', reply.signature)
        self.assertIn('no such name', reply.body[0])
        self.assertIsNone(dbus_probe._UNIQUE_NAME.search(reply.body[0]),
                          'the error text must not parse as a unique name')


@unittest.skipUnless(HAVE_WIRE, 'dbus-next is not installed, so no wire can be spoken')
class TheProbeReadsWhatABusSends(unittest.TestCase):
    """The parsers, fed the values a bus produced rather than values written to fit."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.socket_path = Path(self.directory.name) / 'bus.sock'
        self.bus = dbus_bus.FakeBus(
            owners={dbus_probe.NOTIFICATION_BUS_NAME: ':1.42'},
            pids={':1.42': 1234})
        self.server = dbus_bus.start(self.socket_path, self.bus)
        self.addCleanup(self.server.shutdown)

    def real_values(self):
        owner = dbus_bus.call(self.socket_path, dbus_bus.GET_NAME_OWNER,
                              [dbus_probe.NOTIFICATION_BUS_NAME])
        pid = dbus_bus.call(self.socket_path, dbus_bus.GET_CONNECTION_PID, [owner.body[0]])
        return owner.body[0], pid.body[0]

    def test_the_unique_name_pattern_matches_a_real_unique_name(self):
        unique, _ = self.real_values()
        match = dbus_probe._UNIQUE_NAME.search(f'   string "{unique}"')
        self.assertIsNotNone(match, f'the parser cannot read the unique name {unique!r}')
        self.assertEqual(unique, match.group(1))

    def test_the_pid_pattern_matches_a_real_pid(self):
        _, pid = self.real_values()
        match = dbus_probe._UNIX_PID.search(f'   uint32 {pid}')
        self.assertIsNotNone(match, f'the parser cannot read the pid {pid!r}')
        self.assertEqual(pid, int(match.group(1)))

    def test_the_probe_reads_a_whole_answer_built_from_a_real_reply(self):
        unique, pid = self.real_values()
        answers = iter([
            Answer(command=('dbus-send',), returncode=0,
                   stdout=dbus_send_output('string', f'"{unique}"')),
            Answer(command=('dbus-send',), returncode=0,
                   stdout=dbus_send_output('uint32', str(pid))),
        ])
        owner = dbus_probe.owner_of(dbus_probe.NOTIFICATION_BUS_NAME,
                                    run=lambda *a, **k: next(answers))
        self.assertTrue(owner.searched)
        self.assertEqual(unique, owner.unique_name)
        self.assertEqual(pid, owner.pid)
        self.assertIsNone(owner.note, 'a complete answer should carry no complaint')

    def test_the_name_has_no_owner_is_read_as_an_answer_not_as_a_failure(self):
        """The bus said `NameHasNoOwner`, which is a fact, not a probe that did not run."""
        owner = dbus_probe.owner_of(
            'org.example.Nobody',
            run=lambda *a, **k: Answer(command=('dbus-send',), returncode=1, stdout='',
                                       stderr='Error org.freedesktop.DBus.Error.'
                                              'NameHasNoOwner: no such name'))
        self.assertTrue(owner.searched, 'the bus was asked and answered')
        self.assertFalse(owner.owned)
        self.assertIn('no process owns this name', owner.note or '')

    def test_a_missing_dbus_send_is_not_read_as_a_free_name(self):
        owner = dbus_probe.owner_of('anything', run=lambda *a, **k: None)
        self.assertFalse(owner.searched)
        self.assertFalse(owner.owned)
        self.assertIn('not installed', owner.note or '')

    def test_an_unparseable_success_does_not_prove_the_name_is_free(self):
        owner = dbus_probe.owner_of(
            'anything', run=lambda *a, **k: Answer(command=('dbus-send',), returncode=0,
                                                   stdout='method return\n'))
        self.assertFalse(owner.searched,
                         'a reply that could not be read is not evidence of absence')
        self.assertFalse(owner.owned)


if __name__ == '__main__':  # pragma: no cover
    unittest.main()

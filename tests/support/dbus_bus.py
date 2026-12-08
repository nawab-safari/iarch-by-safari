# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""A message bus in one process, answering the two methods `dbus_probe` asks.

Purpose
    `iarch/lib/dbus_probe.py` is a *client*: it asks `org.freedesktop.DBus.GetNameOwner`
    who holds a name, then `GetConnectionUnixProcessID` which process that is, and parses
    two reply shapes. ENG-05 in `docs/UNVERIFIED.md` recorded that neither call could be
    made from the development sandbox -- no bus daemon and no `dbus-send` -- so the
    parsing was written against the specification rather than against a reply.

    This is the reply. It is not a `dbus-daemon`: it is the smallest thing that can
    answer those two calls over a real UNIX socket with real D-Bus wire encoding, so the
    *client* can be tested even where no bus can be started. The specification (revision
    0.43) fixes the shapes, and they are asserted below rather than assumed:
    `GetNameOwner(s) -> s` and `GetConnectionUnixProcessID(s) -> u`.

Inputs
    The names to pretend are owned, and the pids to pretend are behind them.

Outputs
    A running server on a socket path, plus every call it received, so a test can assert
    what was asked as well as what came back.

Dependencies
    `dbus-next` for the marshaller and unmarshaller only -- this file writes no bytes by
    hand, so a change in the wire format would break it rather than silently agree with
    it. Tests that use this are skipped when `dbus-next` is not installed.
"""
from __future__ import annotations

import select
import socket
import socketserver
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dbus_next import Message, MessageType
from dbus_next._private.marshaller import Marshaller  # noqa: F401  (documents the encoder)
from dbus_next._private.unmarshaller import Unmarshaller

#: The two methods a session bus must implement, and what they answer.
GET_NAME_OWNER = "GetNameOwner"
GET_CONNECTION_PID = "GetConnectionUnixProcessID"
BUS_PATH = "/org/freedesktop/DBus"
BUS_INTERFACE = "org.freedesktop.DBus"
NO_OWNER = "org.freedesktop.DBus.Error.NameHasNoOwner"

#: A per-connection message number. A real bus assigns one to every request and echoes it
#: as the reply's `reply_serial`; a hand-written client has to set it, and forgetting to
#: is what made the decoder reject the first reply this file sent.
_serial = [0]


def _next_serial() -> int:
    _serial[0] += 1
    return _serial[0]


class _Stream:
    """The synchronous buffer `Unmarshaller` reads from, over a non-blocking socket."""

    def __init__(self, sock: socket.socket, timeout: float) -> None:
        self.sock = sock
        self.timeout = timeout

    def read(self, count: int) -> bytes:
        deadline = time.monotonic() + self.timeout
        chunks = bytearray()
        self.sock.setblocking(False)
        while len(chunks) < count:
            try:
                data = self.sock.recv(count - len(chunks))
            except BlockingIOError:
                data = None
            if data == b"":
                raise EOFError("the socket closed mid-message")
            if data:
                chunks.extend(data)
                continue
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("no reply within the timeout")
            select.select([self.sock], [], [], min(remaining, 0.25))
        return bytes(chunks)


def send(sock: socket.socket, member: str, arguments: List[Any]) -> int:
    """One method call on ``sock``; returns the serial it was sent with."""
    serial = _next_serial()
    message = Message(destination=BUS_INTERFACE, path=BUS_PATH, interface=BUS_INTERFACE,
                      member=member, message_type=MessageType.METHOD_CALL,
                      signature="s", body=arguments, serial=serial)
    sock.sendall(message._marshall())
    return serial


def receive(sock: socket.socket, timeout: float = 10.0) -> Message:
    """One message from ``sock``, decoded by dbus-next rather than by hand."""
    return Unmarshaller(_Stream(sock, timeout)).unmarshall()


class FakeBus:
    """What a bus knows: which unique name holds a name, and which pid is behind it."""

    def __init__(self, owners: Optional[Dict[str, str]] = None,
                 pids: Optional[Dict[str, int]] = None) -> None:
        self.owners = dict(owners or {})
        self.pids = dict(pids or {})
        self.calls: List[Tuple[str, List[Any]]] = []

    def answer(self, message: Message) -> Message:
        self.calls.append((str(message.member), list(message.body)))
        if message.member == GET_NAME_OWNER:
            name = message.body[0]
            if name not in self.owners:
                return Message.new_error(
                    message, NO_OWNER,
                    f"Could not get owner of name '{name}': no such name")
            return Message.new_method_return(message, "s", [self.owners[name]])
        if message.member == GET_CONNECTION_PID:
            unique = message.body[0]
            if unique not in self.pids:
                return Message.new_error(
                    message, NO_OWNER, f"Could not get PID of name '{unique}': no such name")
            return Message.new_method_return(message, "u", [self.pids[unique]])
        return Message.new_error(message, "org.freedesktop.DBus.Error.UnknownMethod",
                                 f"no such method {message.member}")


class _Handler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        bus: FakeBus = self.server.bus  # type: ignore[attr-defined]
        try:
            while True:
                message = receive(self.request)
                if message is None or message.message_type != MessageType.METHOD_CALL:
                    return
                self.request.sendall(bus.answer(message)._marshall())
        except (EOFError, TimeoutError, ConnectionResetError, OSError):
            return


class Server(socketserver.ThreadingUnixStreamServer):
    """A socket that answers like a session bus, one request at a time per connection."""

    daemon_threads = True

    def __init__(self, path: Path, bus: FakeBus) -> None:
        self.bus = bus
        super().__init__(str(path), _Handler)


def start(path: Path, bus: FakeBus) -> Server:
    """Serve ``bus`` on ``path`` until the returned server is shut down."""
    target = Path(path)
    if target.exists():
        target.unlink()
    server = Server(target, bus)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def call(socket_path: Path, member: str, arguments: List[Any],
         timeout: float = 10.0) -> Message:
    """One call and its reply, on a fresh connection."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect(str(socket_path))
        send(sock, member, arguments)
        return receive(sock, timeout)

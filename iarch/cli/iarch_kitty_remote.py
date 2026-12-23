# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Restricted local kitty remote-control operations over an owner-only Unix socket."""
from __future__ import annotations
import argparse
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

class RemoteError(ValueError):
    """Unsafe or unavailable kitty control request."""

def socket_target(env: Mapping[str,str]) -> str:
    """Accept only a live filesystem socket owned by this user beneath XDG_RUNTIME_DIR."""
    runtime_value=env.get('XDG_RUNTIME_DIR','')
    runtime=Path(runtime_value).resolve() if runtime_value else None
    value=env.get('KITTY_LISTEN_ON','')
    if runtime is None or not runtime.is_absolute() or not value.startswith('unix:') or value.startswith('unix:@'):
        raise RemoteError('KITTY_LISTEN_ON must name a filesystem Unix socket; start kitty with the restricted socket config')
    try:
        runtime_info=runtime.stat()
        if runtime_info.st_uid != os.getuid() or runtime_info.st_mode & 0o077:
            raise RemoteError('XDG_RUNTIME_DIR must be owned by this user and private')
        path=Path(value[5:])
        info=path.lstat()
    except OSError as exc:
        raise RemoteError(f'kitty socket is unavailable: {exc}') from exc
    if stat.S_ISLNK(info.st_mode):
        raise RemoteError('kitty socket path must not be a symlink')
    resolved=path.resolve()
    try: resolved.relative_to(runtime)
    except ValueError as exc: raise RemoteError('kitty socket is outside XDG_RUNTIME_DIR') from exc
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RemoteError('kitty socket must be a private Unix socket owned by this user (mode 0600)')
    return 'unix:'+str(resolved)

def command_for(action: str, value: str, socket: str, kitty: str) -> list[str]:
    """Build one allowlisted kitty @ command; never accept arbitrary remote-control verbs."""
    base=[kitty,'@','--to',socket]
    if action=='recolor':
        path=Path(value).resolve()
        if path.name!='colors.conf' or path.parent.name!='iarch': raise RemoteError('recolor path must be the managed iarch/colors.conf')
        return base+['set-colors','--all',str(path)]
    if action=='font-size':
        try: size=float(value)
        except ValueError as exc: raise RemoteError('font size must be numeric') from exc
        if not 7<=size<=36: raise RemoteError('font size must be between 7 and 36 points')
        return base+['set-font-size',str(size)]
    if action=='opacity':
        try: opacity=float(value)
        except ValueError as exc: raise RemoteError('opacity must be numeric') from exc
        if not 0.2<=opacity<=1: raise RemoteError('opacity must be between 0.2 and 1')
        return base+['set-background-opacity',str(opacity)]
    raise RemoteError('unsupported kitty remote action')

def run(action: str, value: str, *, env: Optional[Mapping[str,str]]=None,
        runner: Callable[...,object]=subprocess.run) -> str:
    environ=os.environ if env is None else env
    socket=socket_target(environ)
    kitten=shutil.which('kitten')
    if not kitten: raise RemoteError('kitty remote-control client (kitten) is not installed; no command was run')
    argv=command_for(action,value,socket,kitten)
    try: result=runner(argv,check=False,capture_output=True,text=True,timeout=5)
    except (OSError,subprocess.TimeoutExpired) as exc: raise RemoteError(f'kitty remote request failed: {exc}') from exc
    if result.returncode: raise RemoteError((result.stderr or result.stdout or 'kitty rejected the request').strip()[:300])
    return 'kitty '+action+' applied over the private Unix socket'

def main(argv: Optional[Sequence[str]]=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ('recolor','font-size','opacity'):
        item=sub.add_parser(action);item.add_argument('value')
    args=parser.parse_args(argv)
    try: print(run(args.action,args.value))
    except RemoteError as exc: print(f'iarch-kitty-remote: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__': raise SystemExit(main())

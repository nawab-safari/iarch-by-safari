# fish look adapter

`look.fish.in` renders a managed color-variable block into the dedicated fish `conf.d` target. The manifest validates the proposed file with fish's no-execution parser before writing it. No reload command is sent: new interactive fish processes read `conf.d`; existing shells are left alone. The live parser and interactive color meanings remain `LOOK-01` in `docs/UNVERIFIED.md` until checked on a real session.

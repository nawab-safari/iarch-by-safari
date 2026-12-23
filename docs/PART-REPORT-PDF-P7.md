# Premium Customization PDF — Part 7: Live Wallpapers

## Status

**Partially implemented; not complete.** Added a CLI and Files Settings controls for applying a verified library image, manually applying the current slot from a named time-of-day schedule, and restoring the daemon cache. Added bounded video ingest: ffprobe validates one allowlisted video stream, 10-minute duration and 4K dimensions; ffmpeg creates a 1080p-or-smaller VP9 derivative with fixed argv, timeouts and byte caps. Original video is preserved. The adapter inspects installed `awww` help first, checks image/output/transition/query/restore verbs, queries daemon responsiveness, restricts library images and output identifiers, uses argv-only commands and fails closed when capabilities are absent. It never installs, starts or kills a daemon.

## Safety and verification boundary

The sandbox has no `awww` executable or live Wayland session. Arch and Fedora installers now include ffmpeg/ffprobe for asset ingest. GitHub's `x-ports/xwww` v0.13.2 README identifies that project as a fork of `awww`; its current CLI names are not assumed to apply unchanged to the installed `awww`. The runtime adapter requires the installed command's own help to affirm each option before mutation. Cross-checked fork reference: `https://github.com/x-ports/xwww/tree/v0.13.2` and source commit `20cbf74668011c6baee56f35dbd76db661fa0110`. Fake-runner tests prove command gating; live compatibility remains unverified.

## Remaining acceptance

- Identify and pin the authoritative upstream project and supported version; record exact help/source for daemon, apply, restore, transition and output-selection commands.
- Video import/optimization and CLI are implemented; video asset application remains disabled until the installed daemon help proves a video verb and accepted options. Settings currently lists/apply-controls still images only.
- Add an explicit, reversible scheduler lifecycle, per-output video policy and daemon ownership semantics (without killing/starting processes not owned by iArch).
- Run on a live supported compositor and mark runtime acceptance UNTESTED-LIVE until then.

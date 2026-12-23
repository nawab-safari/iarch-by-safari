# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Manifest-driven, transactional look template deployment.

Manifests are trusted repository data; user look values and target paths are not. External
validators/reload hooks are argv arrays, never shell strings. Missing tools are safe skips.
"""
from __future__ import annotations

import json
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from . import app_settings, core
from .errors import EngineError
from .hooks import ManifestHooks


def _merge_output(existing: str, content: str, format_name: str) -> str:
    if format_name == "stylesheet-managed":
        return core.merge_managed(existing, content, "/* >>> iArch managed >>> */",
                                  "/* <<< iArch managed <<< */")[0]
    if format_name == "managed-markers":
        return core.merge_managed(existing, content)[0]
    return content


class Engine(ManifestHooks):
    def __init__(self, repo: Path, home: Path, state: Path,
                 runner: Any = subprocess.run) -> None:
        self.repo, self.home, self.state, self.runner = repo, home, state, runner
        self.templates = repo / "data" / "templates"
        self.backups = state / "backups"
        self.journal = state / "look-apply.json"

    def manifests(self) -> Dict[str, Dict[str, Any]]:
        found: Dict[str, Dict[str, Any]] = {}
        if not self.templates.is_dir():
            return found
        for path in sorted(self.templates.glob("*/manifest.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise EngineError(f"cannot read {path}: {exc}") from exc
            app = path.parent.name
            allowed = {"_copyright", "required_tool", "outputs", "target", "template", "format",
                       "validate", "reload", "verify", "minimum_version", "safe_skip"}
            if "required_tool" not in data or set(data) - allowed:
                raise EngineError(f"{path} has missing or unknown manifest keys")
            if not app.replace("-", "").isalnum():
                raise EngineError(f"unsafe app id in {path}")
            specs = data.get("outputs")
            if specs is None:
                specs = [{key: data[key] for key in ("target", "template", "format", "validate")
                          if key in data}]
            if not isinstance(specs, list) or not specs:
                raise EngineError(f"{path} must carry one output or a non-empty outputs list")
            outputs = []
            for spec in specs:
                if not isinstance(spec, dict) or not {"target", "template", "format"} <= set(spec):
                    raise EngineError(f"{path} has an output missing target/template/format")
                if set(spec) - {"target", "template", "format", "validate"}:
                    raise EngineError(f"{path} output has unknown keys")
                target = core.target_path(self.home, spec["target"])
                template = (path.parent / spec["template"]).resolve()
                try:
                    template.relative_to(path.parent.resolve())
                except ValueError as exc:
                    raise EngineError(f"template path escapes {path.parent}") from exc
                if not template.is_file():
                    raise EngineError(f"template missing: {template}")
                if spec["format"] not in ("managed-markers", "stylesheet-managed", "dedicated-file"):
                    raise EngineError(f"unsupported format in {path}: {spec['format']}")
                outputs.append({**spec, "_target": target, "_template": template})
            found[app] = {**data, "_manifest": path, "_outputs": outputs,
                          "_target": outputs[0]["_target"], "_template": outputs[0]["_template"],
                          "format": outputs[0]["format"]}
        return found

    def app_status(self, look: Mapping[str, Any]) -> List[Dict[str, Any]]:
        switches = app_settings.load(self.home)["apps"]
        manifests = self.manifests()
        catalog = {"fish": "fish", "prompt": "starship", "kitty": "kitty",
                   "thunar": "thunar", "bar": "noctalia", "dock": "quickshell",
                   "wallpaper": "swww"}
        last_applied: Dict[str, str] = {}
        if self.journal.is_file():
            try:
                journal = json.loads(self.journal.read_text(encoding="utf-8"))
                stamp = datetime.fromtimestamp(float(journal["applied_at"]), timezone.utc).isoformat()
                for entry in journal.get("files", []):
                    last_applied[str(Path(entry["path"]).resolve())] = stamp
            except (OSError, ValueError, KeyError, TypeError):
                last_applied = {}
        rows = []
        for app, tool_name in catalog.items():
            manifest = manifests.get(app)
            tool_name_required = str(manifest["required_tool"]) if manifest else tool_name
            tool = shutil.which(tool_name_required)
            version_ok = (self._version_supported(tool_name_required, str(manifest["minimum_version"]))
                          if tool and manifest and manifest.get("minimum_version") else True)
            target = manifest["_target"] if manifest else None
            content = target.read_text(encoding="utf-8") if target and target.is_file() else ""
            managed = ((core.OPEN in content and core.CLOSE in content) or
                       ("/* >>> iArch managed >>> */" in content and "/* <<< iArch managed <<< */" in content))
            drifted = False
            if manifest and managed:
                rendered = core.render(manifest["_template"].read_text(encoding="utf-8"), look)
                expected = _merge_output(content, rendered, manifest["format"])
                drifted = content != expected
            enabled = bool(switches.get(app, False))
            status = ("not installed" if not tool else "unsupported version" if not version_ok else
                      "off" if not enabled else "not managed" if not manifest else
                      "partly" if drifted else "themed" if managed else "off")
            rows.append({"app": app, "installed": bool(tool), "version_supported": version_ok,
                         "enabled": enabled,
                         "managed": managed, "drifted": drifted, "status": status,
                         "target": str(target) if target else None,
                         "last_applied": last_applied.get(str(target.resolve())) if target else None})
        return rows

    def render_app(self, app: str, look: Mapping[str, Any]) -> Tuple[Path, bytes]:
        manifests = self.manifests()
        if app not in manifests:
            raise EngineError(f"no manifest for {app}; add one under data/templates/{app}/")
        manifest = manifests[app]
        content = core.render(manifest["_template"].read_text(encoding="utf-8"), look)
        target: Path = manifest["_target"]
        old = target.read_text(encoding="utf-8") if target.is_file() else ""
        result = _merge_output(old, content, manifest["format"])
        return target, result.encode("utf-8")

    def _shell_settings(self) -> Dict[str, Any]:
        defaults_path = self.repo / "data/settings.default.json"
        defaults = (json.loads(defaults_path.read_text(encoding="utf-8"))["shell"]
                    if defaults_path.is_file() else {"enabled": True, "abbreviations": True,
                    "key_bindings": True, "vi_mode": False, "safe_functions": True,
                    "zoxide": False, "atuin": False, "direnv": False,
                    "long_command_notifications": False, "long_command_seconds": 30,
                    "greeting": "quiet", "greeting_prompts": 1, "prompt_preset": "classic"})
        user_path = self.home / ".config/iarch/settings.json"
        if user_path.is_file():
            user = json.loads(user_path.read_text(encoding="utf-8"))
            values = user.get("shell", {})
            if not isinstance(values, dict) or set(values) - set(defaults):
                raise EngineError("shell settings contain unknown keys")
            defaults.update(values)
        for key in ("enabled", "abbreviations", "key_bindings", "vi_mode", "safe_functions", "zoxide", "atuin", "direnv", "long_command_notifications"):
            if type(defaults[key]) is not bool:
                raise EngineError(f"shell.{key} must be boolean")
        if type(defaults["greeting_prompts"]) is not int or not 1 <= defaults["greeting_prompts"] <= 20:
            raise EngineError("shell.greeting_prompts must be an integer from 1 to 20")
        if type(defaults["long_command_seconds"]) is not int or not 1 <= defaults["long_command_seconds"] <= 3600:
            raise EngineError("shell.long_command_seconds must be an integer from 1 to 3600")
        if defaults["greeting"] not in ("quiet", "fast") or defaults["prompt_preset"] not in ("classic", "minimal", "git-aware", "informative", "compact-icons", "pure-fish"):
            raise EngineError("shell greeting or prompt preset is unsupported")
        return defaults

    def _terminal_settings(self, look: Mapping[str, Any]) -> Dict[str, Any]:
        defaults = json.loads((self.repo / "data/settings.default.json").read_text(encoding="utf-8"))["terminal"]
        user_path = self.home / ".config/iarch/settings.json"
        if user_path.is_file():
            user = json.loads(user_path.read_text(encoding="utf-8"))
            values = user.get("terminal", {})
            if not isinstance(values, dict) or set(values) - set(defaults):
                raise EngineError("terminal settings contain unknown keys")
            defaults.update(values)
        if defaults.get("style_preset") not in ("theme", "custom"):
            raise EngineError("terminal.style_preset must be theme or custom")
        if defaults.get("custom_font_enabled", True) is not True and defaults.get("custom_font_enabled", True) is not False:
            raise EngineError("terminal.custom_font_enabled must be boolean")
        if defaults.get("custom_font_enabled", True) is False:
            defaults["font_family"] = (look.get("fonts") or {}).get("mono", defaults["font_family"])
        if defaults["style_preset"] == "theme":
            shared_font = (look.get("fonts") or {}).get("mono")
            if isinstance(shared_font, str) and shared_font:
                defaults["font_family"] = shared_font
            theme_id = str((look.get("apps") or {}).get("kitty", ""))
            if not theme_id or theme_id == "default":
                settings_path = self.home / ".config/iarch/settings.json"
                if settings_path.is_file():
                    try:
                        theme_id = str(json.loads(settings_path.read_text(encoding="utf-8")).get("theme", {}).get("colour_preset", ""))
                    except (OSError, ValueError, AttributeError) as exc:
                        raise EngineError(f"cannot read selected theme for kitty: {exc}") from exc
            theme_apps = self.repo / "data/themes" / theme_id / "apps.json"
            preset_file = self.repo / "data/design/kitty-presets.json"
            kitty_preset = None
            if theme_apps.is_file():
                try:
                    kitty_preset = json.loads(theme_apps.read_text(encoding="utf-8"))["kitty"]
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    raise EngineError(f"cannot read kitty preset for {theme_id}: {exc}") from exc
            elif preset_file.is_file():
                try:
                    kitty_preset = json.loads(preset_file.read_text(encoding="utf-8"))["presets"].get(theme_id)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    raise EngineError(f"cannot read classic kitty presets: {exc}") from exc
            if isinstance(kitty_preset, Mapping):
                for key in ("opacity", "padding", "tab_style", "cursor_shape", "cursor_trail"):
                    if key in kitty_preset:
                        defaults[key] = kitty_preset[key]
        if not isinstance(defaults["font_family"], str) or not re.fullmatch(r"[A-Za-z0-9 _.-]{1,64}", defaults["font_family"]):
            raise EngineError("terminal.font_family must contain 1–64 letters, digits, spaces, dots or dashes")
        for key, low, high in (("font_size", 7, 36), ("opacity", 0.2, 1)):
            value = defaults[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                raise EngineError(f"terminal.{key} is outside the supported range {low}–{high}")
        if type(defaults["scrollback_lines"]) is not int or not 1000 <= defaults["scrollback_lines"] <= 1000000:
            raise EngineError("terminal.scrollback_lines must be from 1000 to 1000000")
        for key, choices in {"padding": ("tight", "comfortable", "airy"),
                "tab_style": ("fade", "powerline", "separator", "slant"),
                "tab_position": ("top", "bottom"), "cursor_shape": ("beam", "block", "underline"),
                "layout": ("splits", "stack", "tall")}.items():
            if defaults[key] not in choices:
                raise EngineError(f"terminal.{key} must be one of {', '.join(choices)}")
        for key in ("ligatures", "dynamic_opacity", "cursor_blink", "cursor_trail", "shell_integration",
                    "copy_on_select", "paste_confirm", "remote_control", "tab_numbers"):
            if type(defaults[key]) is not bool:
                raise EngineError(f"terminal.{key} must be boolean")
        return defaults

    def render_outputs(self, app: str, look: Mapping[str, Any]) -> List[Tuple[Path, bytes, Dict[str, Any]]]:
        """Render all independent output files declared by an app manifest."""
        manifest = self.manifests()[app]
        rendered = []
        shell = self._shell_settings() if app == "fish" else {}
        terminal = self._terminal_settings(look) if app == "kitty" else {}
        padding = {"tight": 8, "comfortable": 16, "airy": 24}
        terminal_render = dict(terminal)
        if terminal:
            terminal_render.update({
                "padding_px": padding[terminal["padding"]],
                "ligature_mode": "never" if terminal["ligatures"] else "always",
                "cursor_blink_interval": 0.5 if terminal["cursor_blink"] else 0,
                "cursor_trail_ms": 2 if terminal["cursor_trail"] else 0,
                "dynamic_opacity_value": "yes" if terminal["dynamic_opacity"] else "no",
                "paste_actions": "confirm,confirm-if-large,replace-dangerous-control-codes" if terminal["paste_confirm"] else "replace-dangerous-control-codes",
                "remote_mode": "socket-only" if terminal["remote_control"] else "no",
                "listen_on": "unix:${XDG_RUNTIME_DIR}/iarch-kitty-{kitty_pid}.sock" if terminal["remote_control"] else "none",
                "shell_integration_value": "enabled" if terminal["shell_integration"] else "disabled",
                "copy_on_select_value": "yes" if terminal["copy_on_select"] else "no",
                "tab_bar_edge_value": terminal["tab_position"],
                "tab_title_template": "{index}: {title}" if terminal["tab_numbers"] else "{title}",
                "scrollback_pager_argv": "python3 " + shlex.quote(str(self.home / ".config/kitty/iarch/scrollback_pager.py")),
            })
        for output in manifest["_outputs"]:
            target = output["_target"]
            template = output["_template"].read_text(encoding="utf-8")
            for key, value in shell.items():
                encoded = ("1" if value else "0") if type(value) is bool else str(value)
                template = template.replace("{{shell." + key + "}}", encoded)
            for key, value in terminal_render.items():
                template = template.replace("{{terminal." + key + "}}", str(value))
            content = core.render(template, look)
            old = target.read_text(encoding="utf-8") if target.is_file() else ""
            data = _merge_output(old, content, output["format"])
            rendered.append((target, data.encode("utf-8"), {**manifest, **output}))
        return rendered

    def render_to(self, directory: Path, apps: Sequence[str], look: Mapping[str, Any]) -> List[str]:
        """Render selected outputs into a caller-owned scratch directory, never HOME."""
        core.validate_look(look)
        manifests = self.manifests()
        selected = list(apps) or list(manifests)
        written = []
        for app in selected:
            if app not in manifests:
                continue
            for target, data, _ in self.render_outputs(app, look):
                relative = target.relative_to(self.home.resolve())
                destination = directory / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                written.append(str(destination))
        return written

    def _version_supported(self, tool: str, minimum: str) -> bool:
        executable = shutil.which(tool)
        if not executable:
            return False
        try:
            result = self.runner([executable, "--version"], check=False, capture_output=True,
                                 text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return False
        match = re.search(r"(\d+)\.(\d+)\.(\d+)", result.stdout + result.stderr)
        if result.returncode or not match:
            return False
        actual = tuple(map(int, match.groups()))
        required = tuple(map(int, minimum.split(".")))
        return actual >= required

    def apply(self, apps: Sequence[str], look: Mapping[str, Any], dry_run: bool = False,
              no_shell_extras: bool = False) -> List[str]:
        core.validate_look(look)
        manifests = self.manifests()
        switches = app_settings.load(self.home)["apps"]
        selected = list(apps) or [name for name, enabled in switches.items() if enabled]
        plan: List[Tuple[str, Path, bytes, Optional[bytes], Dict[str, Any]]] = []
        skipped = []
        for app in selected:
            if app not in manifests:
                skipped.append(f"{app}: no verified template manifest; skipped")
                continue
            manifest = manifests[app]
            required_tool = str(manifest["required_tool"])
            if not shutil.which(required_tool):
                skipped.append(f"{app}: {required_tool} is not installed; skipped")
                continue
            minimum = manifest.get("minimum_version")
            if minimum and not self._version_supported(required_tool, str(minimum)):
                skipped.append(f"{app}: {required_tool} version is unknown or below {minimum}; skipped safely")
                continue
            outputs = self.render_outputs(app, look)
            if app == "fish" and not self._shell_settings()["enabled"]:
                outputs = [item for item in outputs if item[0].name in ("90-iarch-look.fish", "00-iarch-shell-settings.fish")]
            if no_shell_extras and app == "fish":
                outputs = [item for item in outputs if "shell-" not in item[0].name and
                           item[0].name != "iarch-look.fish"]
            for target, data, output_manifest in outputs:
                self._validate_bytes(output_manifest, target, data)
                before = target.read_bytes() if target.is_file() else None
                plan.append((app, target, data, before, output_manifest))
        lines = [f"{app}: {target} ({'create' if before is None else 'update'})"
                 for app, target, _, before, _ in plan]
        lines.extend(skipped)
        if dry_run:
            return lines
        applied: List[Tuple[Path, Optional[bytes]]] = []
        try:
            for app, target, data, before, manifest in plan:
                if before is not None:
                    core.atomic_write(target, data, self.backups)
                else:
                    core.atomic_write(target, data, self.backups)
                applied.append((target, before))
                self._reload(manifest)
                self._verify(manifest, target)
            self._save_journal(applied)
        except Exception as exc:
            rollback_errors = []
            manifest_by_target = {item["_target"]: item for item in manifests.values()}
            for target, before in reversed(applied):
                try:
                    if before is None:
                        target.unlink(missing_ok=True)
                    else:
                        core.atomic_write(target, before, self.backups)
                    prior_manifest = manifest_by_target.get(target)
                    if prior_manifest:
                        self._reload(prior_manifest)
                except (OSError, EngineError) as rollback_exc:
                    rollback_errors.append(f"{target}: {rollback_exc}")
            suffix = (" Rollback incomplete; inspect: " + "; ".join(rollback_errors)) if rollback_errors else " Previous bytes restored."
            raise EngineError(f"apply failed: {exc}.{suffix} Retry after checking the named app's validator and reload hook.") from exc
        return lines

    def _save_journal(self, applied: Iterable[Tuple[Path, Optional[bytes]]]) -> None:
        self.state.mkdir(parents=True, exist_ok=True)
        payload = {"applied_at": time.time(), "undo_seconds": 600,
                   "files": [{"path": str(path), "before": before.decode("utf-8") if before is not None else None}
                             for path, before in applied]}
        temp = self.journal.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(temp, self.journal)

    def revert(self, app: str) -> str:
        """Restore the previous bytes for one app, including removal of a new file."""
        manifests = self.manifests()
        if app not in manifests:
            raise EngineError(f"no managed target for {app}; no file was changed")
        target = manifests[app]["_target"]
        if self.journal.is_file():
            payload = json.loads(self.journal.read_text(encoding="utf-8"))
            if time.time() - float(payload.get("applied_at", 0)) > float(payload.get("undo_seconds", 600)):
                raise EngineError("the ten-minute undo window has expired")
            files = payload.get("files", [])
            for index, entry in enumerate(files):
                if Path(entry.get("path", "")).resolve() != target.resolve():
                    continue
                before = entry.get("before")
                current = target.read_bytes() if target.is_file() else None
                try:
                    if before is None:
                        target.unlink(missing_ok=True)
                    else:
                        core.atomic_write(target, before.encode("utf-8"), self.backups)
                    self._reload(manifests[app])
                except (OSError, EngineError) as exc:
                    if current is None:
                        target.unlink(missing_ok=True)
                    else:
                        core.atomic_write(target, current, self.backups)
                    raise EngineError(f"revert failed: {exc}; current bytes restored") from exc
                files.pop(index)
                if files:
                    payload["files"] = files
                    temp = self.journal.with_suffix(".tmp")
                    temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                    os.replace(temp, self.journal)
                else:
                    self.journal.unlink(missing_ok=True)
                return str(target)
        identity = hashlib.sha256(str(target.resolve()).encode("utf-8")).hexdigest()[:8]
        backups = sorted(self.backups.glob(f"{target.name}.{identity}.*.bak"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        if not backups:
            raise EngineError(f"no backup exists for {target}; apply the look before reverting")
        core.atomic_write(target, backups[0].read_bytes(), self.backups)
        self._reload(manifests[app])
        return str(target)

    def undo(self) -> List[str]:
        if not self.journal.is_file():
            raise EngineError("no previous look apply to undo; apply a look first")
        try:
            payload = json.loads(self.journal.read_text(encoding="utf-8"))
            files = payload["files"]
            if time.time() - float(payload["applied_at"]) > float(payload.get("undo_seconds", 600)):
                raise ValueError("the ten-minute undo window has expired")
            if not isinstance(files, list):
                raise ValueError("files must be a list")
            ordered = list(reversed(files))
            prepared = []
            manifest_by_target = {item["_target"].resolve(): item for item in self.manifests().values()}
            for entry in ordered:
                path = Path(entry["path"]).resolve()
                path.relative_to(self.home.resolve())
                before = entry["before"]
                if before is not None and not isinstance(before, str):
                    raise ValueError("journal bytes are not text")
                current = path.read_bytes() if path.is_file() else None
                prepared.append((path, before, current, manifest_by_target.get(path)))
            recovered = []
            completed = []
            try:
                for path, before, current, manifest in prepared:
                    if before is None:
                        path.unlink(missing_ok=True)
                    else:
                        core.atomic_write(path, before.encode("utf-8"), self.backups)
                    completed.append((path, current, manifest))
                    if manifest:
                        self._reload(manifest)
                    recovered.append(str(path))
            except (OSError, EngineError) as apply_exc:
                errors = []
                for path, current, manifest in reversed(completed):
                    try:
                        if current is None:
                            path.unlink(missing_ok=True)
                        else:
                            core.atomic_write(path, current, self.backups)
                        if manifest:
                            self._reload(manifest)
                    except (OSError, EngineError) as rollback_exc:
                        errors.append(f"{path}: {rollback_exc}")
                raise EngineError(f"undo failed: {apply_exc}; prior bytes restored"
                                  + (f"; rollback issues: {'; '.join(errors)}" if errors else "")) from apply_exc
        except (KeyError, ValueError, OSError) as exc:
            raise EngineError(f"undo refused or failed: {exc}; inspect {self.journal}") from exc
        self.journal.unlink(missing_ok=True)
        return recovered

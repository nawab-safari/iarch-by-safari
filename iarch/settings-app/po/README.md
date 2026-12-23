# Settings translations

Urdu source messages are maintained in `ur/LC_MESSAGES/iarch-settings.po`. Regenerate the compiled gettext catalogue with `python3 tools/compile_po.py`; CI runs `--check` so the committed `.mo` cannot drift from the source. The PO uses a deliberately small, parsed subset (msgid/msgstr and quoted continuation lines); unsupported syntax fails instead of being ignored.

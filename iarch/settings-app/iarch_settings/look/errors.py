# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Typed deployment errors with a user-actionable explanation."""

class EngineError(RuntimeError):
    """An app deployment failed; message includes a safe next step."""

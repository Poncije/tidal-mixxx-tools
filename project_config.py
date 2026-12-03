"""Shared, machine-local paths for the Tidal–Mixxx workflow."""

import os
import shutil
from pathlib import Path


def _configured_path(variable, default):
    value = os.environ.get(variable)
    return Path(value).expanduser() if value else default


def tidal_root():
    """Return the music-library root (default: ~/Music/Tidal)."""
    return _configured_path('PNCJ_TIDAL_ROOT', Path.home() / 'Music' / 'Tidal')


def mixxx_database():
    """Return the Mixxx SQLite database path (Linux default)."""
    return _configured_path('MIXXX_DB_PATH', Path.home() / '.mixxx' / 'mixxxdb.sqlite')


def tdl_token_file():
    """Return the token file created by `tdl login`; never copy it between users."""
    return Path.home() / '.tdl' / 'token.json'


def tdl_executable():
    """Find tdl on PATH, falling back to its common per-user install location."""
    return shutil.which('tdl') or str(Path.home() / '.local' / 'bin' / 'tdl')

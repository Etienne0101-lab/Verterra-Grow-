"""Test isolation: point the app at a throwaway SQLite DB for the whole
pytest session, so API tests never touch the real data/verterra.db."""
import os
import tempfile
from pathlib import Path

os.environ["VERTERRA_DB"] = str(Path(tempfile.mkdtemp(prefix="verterra-test-")) / "test.db")

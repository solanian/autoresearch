from __future__ import annotations

from pathlib import Path
import shutil
import tempfile

import pytest


_TMP_ROOT = Path(__file__).resolve().parents[1] / ".pytest_tmp"
_TMP_ROOT.mkdir(parents=True, exist_ok=True)


@pytest.fixture
def tmp_path():
    path = Path(tempfile.mkdtemp(dir=_TMP_ROOT))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)

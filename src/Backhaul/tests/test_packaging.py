"""An install that isn't editable ships only the data files pyproject.toml names."""

from fnmatch import fnmatch
from pathlib import Path

import pytest

_SOURCE = Path(__file__).resolve().parents[1]


def test_every_template_and_script_is_package_data():
    tomllib = pytest.importorskip("tomllib")
    pyproject = tomllib.loads((_SOURCE / "pyproject.toml").read_text(encoding="utf-8"))
    declared = pyproject["tool"]["setuptools"]["package-data"]

    data_files = [*_SOURCE.glob("backhaul/**/*.tmpl"), *_SOURCE.glob("backhaul/**/*.vbs")]
    missing = []
    for path in data_files:
        parts = path.relative_to(_SOURCE).parts
        covered = any(
            fnmatch("/".join(parts[len(package.split(".")):]), pattern)
            for package, patterns in declared.items()
            if list(parts[: len(package.split("."))]) == package.split(".")
            for pattern in patterns
        )
        if not covered:
            missing.append(path.relative_to(_SOURCE).as_posix())

    assert data_files and not missing

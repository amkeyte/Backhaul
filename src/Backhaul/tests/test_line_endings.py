"""Backhaul writes LF on every platform, so a file's line endings never depend on which tool wrote it last.

Without newline="\\n", Python's text mode writes CRLF on Windows while agents' own tools write LF, which left
content files mixed and made byte-level edits fail to match.
"""

from pathlib import Path

from backhaul.foundation import client_registry, filesafety, frontmatter


def _assert_lf_only(p: Path) -> None:
    data = p.read_bytes()
    assert b"\n" in data
    assert b"\r" not in data


def test_frontmatter_write_is_lf(tmp_path: Path):
    p = tmp_path / "doc.md"
    p.write_bytes(b"---\r\ntitle: Hello\r\n---\r\nLine one.\r\nLine two.\r\n")

    doc = frontmatter.parse(p)
    doc.frontmatter["status"] = "open"
    frontmatter.write(doc)

    _assert_lf_only(p)


def test_safe_write_is_lf(tmp_path: Path):
    p = tmp_path / "board.md"
    filesafety.safe_write(p, "# Board\n\n| a | b |\n")

    _assert_lf_only(p)


def test_client_registry_is_lf(tmp_path: Path):
    p = tmp_path / "client-uids.md"
    client_registry.register_uid(p, "AAA", "Alpha")
    client_registry.register_uid(p, "BBB", "Beta")

    _assert_lf_only(p)

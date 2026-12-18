"""Tests for modules/roles (BHRole) — schema, page creation, header, index, and the
claude:// launch-link extraction.

Only synthetic fixtures under tmp_path are used here, never real project data, per
migration/PYTHON_PROJECT_SETUP.md's fixtures note.
"""

import urllib.parse
from pathlib import Path

import pytest

from backhaul.foundation import filesafety
from backhaul.foundation import frontmatter as _frontmatter
from backhaul.modules.roles import create as _create
from backhaul.modules.roles import header as _header
from backhaul.modules.roles import index as _index
from backhaul.modules.roles import launch as _launch
from backhaul.modules.roles.schema import RoleValidationError, validate


# --- schema ----------------------------------------------------------------------------


def test_validate_accepts_minimal_role():
    role = validate({"slug": "qa", "title": "QA / Verification"})
    assert role.id == "qa"
    assert role.status == "active"
    assert role.persona is None


def test_validate_accepts_full_role():
    role = validate(
        {
            "slug": "qa",
            "title": "QA / Verification",
            "persona": "Lothar",
            "purpose": "Independent verifier.",
            "authority": "Can block a phase from closing.",
            "reports_to": "pm",
            "status": "active",
        }
    )
    assert role.persona == "Lothar"
    assert role.authority == "Can block a phase from closing."
    assert role.reports_to == "pm"


def test_validate_rejects_missing_fields():
    with pytest.raises(RoleValidationError):
        validate({"slug": "qa"})


def test_validate_rejects_unknown_status():
    with pytest.raises(RoleValidationError):
        validate({"slug": "qa", "title": "QA", "status": "on-vacation"})


def test_validate_defaults_status_to_active():
    role = validate({"slug": "qa", "title": "QA"})
    assert role.status == "active"


def test_validate_defaults_launch_target_to_cowork():
    role = validate({"slug": "qa", "title": "QA"})
    assert role.launch_target == "cowork"


def test_validate_accepts_code_launch_target():
    role = validate({"slug": "qa", "title": "QA", "launch_target": "code"})
    assert role.launch_target == "code"


def test_validate_rejects_unknown_launch_target():
    with pytest.raises(RoleValidationError):
        validate({"slug": "qa", "title": "QA", "launch_target": "vscode"})


# --- create_role -------------------------------------------------------------------------


def test_create_role_minimal(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA / Verification")
    assert path.name == "qa-verification.md"
    assert path.exists()

    doc = _frontmatter.parse(path)
    assert doc.frontmatter["slug"] == "qa-verification"
    assert doc.frontmatter["id"] == "qa-verification"
    assert doc.frontmatter["status"] == "active"
    assert "# QA / Verification" in doc.body
    assert "## Session bootstrap prompt" in doc.body


def test_create_role_slug_override(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA / Verification", slug="qa")
    assert path.name == "qa.md"


def test_create_role_slug_is_sanitized(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="Whatever", slug="Not A Clean Slug!!")
    assert path.name == "not-a-clean-slug.md"


def test_create_role_full_frontmatter(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(
        roles_root=roles_root,
        title="QA / Verification",
        slug="qa",
        persona="Lothar",
        purpose="Independent verifier.",
        authority="Can block a phase from closing.",
        reports_to="pm",
    )
    doc = _frontmatter.parse(path)
    assert doc.frontmatter["persona"] == "Lothar"
    assert doc.frontmatter["purpose"] == "Independent verifier."
    assert doc.frontmatter["authority"] == "Can block a phase from closing."
    assert doc.frontmatter["reports_to"] == "pm"
    assert "Independent verifier." in doc.body


def test_create_role_refuses_overwrite(tmp_path: Path):
    roles_root = tmp_path / "roles"
    _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    with pytest.raises(filesafety.UnsafeWriteError):
        _create.create_role(roles_root=roles_root, title="QA Again", slug="qa")


def test_create_role_defaults_launch_target_to_cowork(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    assert doc.frontmatter["launch_target"] == "cowork"


def test_create_role_accepts_code_launch_target(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="Dev", slug="dev", launch_target="code")
    doc = _frontmatter.parse(path)
    assert doc.frontmatter["launch_target"] == "code"


# --- launch (bootstrap-prompt extraction + claude:// link building) ----------------------


def test_extract_bootstrap_prompt_finds_fenced_block():
    body = (
        "# Title\n\n"
        "## Session bootstrap prompt\n\n"
        "Paste this in.\n\n"
        "```\n"
        "You are QA.\nDo the thing.\n"
        "```\n\n"
        "## Related pages\n"
    )
    assert _launch.extract_bootstrap_prompt(body) == "You are QA.\nDo the thing."


def test_extract_bootstrap_prompt_is_case_insensitive_and_any_heading_level():
    body = "### session BOOTSTRAP Prompt\n```\nHello\n```\n"
    assert _launch.extract_bootstrap_prompt(body) == "Hello"


def test_extract_bootstrap_prompt_none_when_section_missing():
    assert _launch.extract_bootstrap_prompt("# Title\n\nJust some text.\n") is None


def test_extract_bootstrap_prompt_none_when_no_fence_follows():
    body = "## Session bootstrap prompt\n\nNo fenced block here.\n"
    assert _launch.extract_bootstrap_prompt(body) is None


def test_extract_bootstrap_prompt_ignores_earlier_fences():
    body = (
        "```\nnot this one\n```\n\n"
        "## Session bootstrap prompt\n\n"
        "```\nthis one\n```\n"
    )
    assert _launch.extract_bootstrap_prompt(body) == "this one"


def test_build_launch_link_from_role_page(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(path, project_root=r"C:\_local\source\LunaFlow_A")
    assert link is not None
    # No folder= param — observed to clear the composer when combined with q (see launch.py's
    # module docstring). The project root is folded into the q text itself instead.
    assert "folder=" not in link
    assert link.startswith("claude://cowork/new?q=")
    assert "This%20role%27s%20project%20folder%20is%20C%3A%5C_local%5Csource%5CLunaFlow_A" in link
    assert "You%20are%20QA." in link


def test_build_launch_link_omits_folder_line_without_project_root(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(path)
    assert link == "claude://cowork/new?q=You%20are%20QA."


def test_build_launch_link_uses_code_scheme_when_launch_target_is_code(tmp_path: Path):
    """BH_003 + 2026-09-27 correction: launch_target: code on the role page should build a
    claude-cli://open link (a local Claude Code session), not claude://cowork/new. No
    project-folder preamble text either — a local session already starts in the real
    directory, so project_root becomes the link's own cwd param instead."""
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="Dev", slug="dev", launch_target="code")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are Dev.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(path, project_root=r"C:\_local\source\LunaFlow_A")
    assert link == (
        "claude-cli://open?q=You%20are%20Dev."
        "&cwd=C%3A%5C_local%5Csource%5CLunaFlow_A"
    )


def test_build_launch_link_code_target_omits_cwd_without_project_root(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="Dev", slug="dev", launch_target="code")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are Dev.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(path)
    assert link == "claude-cli://open?q=You%20are%20Dev."


def test_build_launch_link_code_target_ignores_repo_url_and_repo_ref(tmp_path: Path):
    """A local Claude Code session doesn't have Cowork's fresh-sandbox install problem, so
    repo_url/repo_ref (the pip-install preamble's inputs) are accepted but do nothing here --
    no pip install line, no change to the link at all versus omitting them."""
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="Dev", slug="dev", launch_target="code")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are Dev.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(
        path,
        project_root=r"C:\_local\source\LunaFlow_A",
        repo_url="https://github.com/amkeyte/Backhaul",
        repo_ref="dev",
    )
    assert "pip" not in link
    assert link == (
        "claude-cli://open?q=You%20are%20Dev."
        "&cwd=C%3A%5C_local%5Csource%5CLunaFlow_A"
    )


def test_build_launch_link_includes_pip_install_line_when_repo_url_given(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(
        path,
        project_root=r"C:\_local\source\LunaFlow_A",
        repo_url="https://github.com/amkeyte/Backhaul",
    )
    assert link is not None
    assert "folder=" not in link

    decoded = urllib.parse.unquote(link[len("claude://cowork/new?q="):])
    # repo_url preamble comes first, then the project-folder line, then the role's own prompt.
    install_pos = decoded.find('pip install "git+https://github.com/amkeyte/Backhaul.git#subdirectory=src/Backhaul"')
    folder_pos = decoded.find("This role's project folder is C:\\_local\\source\\LunaFlow_A")
    prompt_pos = decoded.find("You are QA.")
    assert -1 < install_pos < folder_pos < prompt_pos


def test_build_launch_link_strips_trailing_git_suffix_from_repo_url(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(path, repo_url="https://github.com/amkeyte/Backhaul.git")
    decoded = urllib.parse.unquote(link[len("claude://cowork/new?q="):])
    assert "Backhaul.git.git" not in decoded
    assert 'git+https://github.com/amkeyte/Backhaul.git#subdirectory=src/Backhaul' in decoded


def test_build_launch_link_pins_repo_ref_when_given(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    link = _launch.build_launch_link(
        path, repo_url="https://github.com/amkeyte/Backhaul", repo_ref="dev"
    )
    decoded = urllib.parse.unquote(link[len("claude://cowork/new?q="):])
    assert 'git+https://github.com/amkeyte/Backhaul.git@dev#subdirectory=src/Backhaul' in decoded


def test_build_launch_link_ignores_repo_ref_without_repo_url(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    # repo_ref with no repo_url is meaningless -- no pip install line to attach it to at all.
    link = _launch.build_launch_link(path, repo_ref="dev")
    decoded = urllib.parse.unquote(link[len("claude://cowork/new?q="):])
    assert "pip install" not in decoded
    assert "@dev" not in decoded


def test_build_launch_link_none_without_bootstrap_prompt(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = roles_root / "empty.md"
    roles_root.mkdir(parents=True)
    doc = _frontmatter.ParsedDoc(
        frontmatter={"id": "empty", "slug": "empty", "title": "Empty"},
        body="# Empty\n\nNo bootstrap prompt section at all.\n",
        path=path,
    )
    _frontmatter.write(doc)

    assert _launch.build_launch_link(path) is None


# --- header --------------------------------------------------------------------------------


def test_refresh_header_inserts_block(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    index_path = tmp_path / "ROLES_INDEX.md"

    _header.refresh_header(path, index_path, project_name="LunaFlow_A")
    content = path.read_text(encoding="utf-8")
    assert "**LunaFlow_A** — [Dashboard](BACKHAUL.md) · [Roles Index](../ROLES_INDEX.md)" in content


def test_refresh_header_is_idempotent(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    index_path = tmp_path / "ROLES_INDEX.md"

    _header.refresh_header(path, index_path)
    once = path.read_text(encoding="utf-8")
    _header.refresh_header(path, index_path)
    assert path.read_text(encoding="utf-8") == once


# --- index -----------------------------------------------------------------------------


def test_build_index_lists_roles_sorted_by_title(tmp_path: Path):
    roles_root = tmp_path / "roles"
    _create.create_role(roles_root=roles_root, title="QA / Verification", slug="qa", persona="Lothar")
    _create.create_role(roles_root=roles_root, title="Architect", slug="architect", persona="Amara")

    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(roles_root, out)
    content = out.read_text(encoding="utf-8")

    assert content.index("Architect") < content.index("QA / Verification")
    assert "Amara" in content
    assert "Lothar" in content


def test_build_index_no_roles_yet(tmp_path: Path):
    roles_root = tmp_path / "roles"
    roles_root.mkdir()
    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(roles_root, out)
    assert "_No roles defined yet._" in out.read_text(encoding="utf-8")


def test_build_index_launch_link_includes_pip_install_when_repo_url_given(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(roles_root, out, repo_url="https://github.com/amkeyte/Backhaul")
    content = out.read_text(encoding="utf-8")
    decoded = urllib.parse.unquote(content)
    assert 'pip install "git+https://github.com/amkeyte/Backhaul.git#subdirectory=src/Backhaul"' in decoded


def test_build_index_launch_link_pins_repo_ref_when_given(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(
        roles_root, out, repo_url="https://github.com/amkeyte/Backhaul", repo_ref="dev"
    )
    content = out.read_text(encoding="utf-8")
    decoded = urllib.parse.unquote(content)
    assert 'git+https://github.com/amkeyte/Backhaul.git@dev#subdirectory=src/Backhaul' in decoded


def test_build_index_edit_link_uses_host_root_when_given(tmp_path: Path):
    # Real backhaul/ convention: content_roots.roles is <project>/backhaul/roles.
    roles_root = tmp_path / "mcRepos" / "backhaul" / "roles"
    _create.create_role(roles_root=roles_root, title="QA", slug="qa")

    out = tmp_path / "mcRepos" / "backhaul" / "ROLES_INDEX.md"
    _index.build_index(roles_root, out, host_root=r"C:\_local\mcRepos")
    content = out.read_text(encoding="utf-8")

    assert "editmd:///C:/_local/mcRepos/backhaul/roles/qa.md" in content
    assert str(tmp_path) not in content


def test_build_index_includes_launch_link_when_bootstrap_prompt_present(tmp_path: Path):
    roles_root = tmp_path / "roles"
    path = _create.create_role(roles_root=roles_root, title="QA", slug="qa")
    doc = _frontmatter.parse(path)
    doc.body = doc.body.replace(
        "(Write the actual bootstrap prompt here: what the role is, what persona it plays if any, what\n"
        "to read before doing anything else — orient, instruments, where the work currently stands —\n"
        "then \"hold your lane\" boundaries, then instructions to summarize back and wait for input\n"
        "rather than starting work immediately.)",
        "You are QA.",
    )
    _frontmatter.write(doc)

    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(roles_root, out, project_root=r"C:\_local\source\LunaFlow_A")
    content = out.read_text(encoding="utf-8")
    assert "[Launch](claude://cowork/new?q=" in content
    assert "folder=" not in content
    assert "You%20are%20QA." in content


def test_build_index_omits_launch_link_without_bootstrap_prompt(tmp_path: Path):
    roles_root = tmp_path / "roles"
    roles_root.mkdir(parents=True)
    path = roles_root / "empty.md"
    doc = _frontmatter.ParsedDoc(
        frontmatter={"id": "empty", "slug": "empty", "title": "Empty"},
        body="# Empty\n\nNo bootstrap prompt section at all.\n",
        path=path,
    )
    _frontmatter.write(doc)

    out = tmp_path / "ROLES_INDEX.md"
    _index.build_index(roles_root, out)
    content = out.read_text(encoding="utf-8")
    assert "claude://cowork/new" not in content
    assert "[Empty]" in content


def test_build_index_includes_header_with_dashboard_path(tmp_path: Path):
    roles_root = tmp_path / "roles"
    _create.create_role(roles_root=roles_root, title="QA", slug="qa")

    out = tmp_path / "ROLES_INDEX.md"
    dashboard_path = tmp_path / "BACKHAUL.md"
    _index.build_index(roles_root, out, dashboard_path=dashboard_path, project_name="mcRepos")
    content = out.read_text(encoding="utf-8")
    assert content.startswith("<!-- bh-header:start -->")
    assert "**mcRepos** — [Dashboard](BACKHAUL.md)" in content


def _make_role_with_prompt(roles_root: Path, title: str, slug: str, prompt: str) -> None:
    path = _create.create_role(roles_root=roles_root, title=title, slug=slug)
    doc = _frontmatter.parse(path)
    start = doc.body.index("(Write the actual bootstrap prompt here")
    end = doc.body.index("rather than starting work immediately.)") + len("rather than starting work immediately.)")
    doc.body = doc.body[:start] + prompt + doc.body[end:]
    _frontmatter.write(doc)


def test_build_index_with_launch_path_moves_launch_links_to_their_own_page(tmp_path: Path):
    roles_root = tmp_path / "roles"
    _make_role_with_prompt(roles_root, "QA", "qa", "You are QA. " + "x" * 2000)
    out = tmp_path / "ROLES_INDEX.md"
    launch = tmp_path / "ROLES_LAUNCH.md"

    _index.build_index(roles_root, out, launch_path=launch, project_root=r"C:\_local\source\LunaFlow_A")

    index = out.read_text(encoding="utf-8")
    page = launch.read_text(encoding="utf-8")
    assert "claude://" not in index
    assert "| Launch |" not in index
    assert "Launch links: [ROLES_LAUNCH.md](ROLES_LAUNCH.md)" in index
    assert "[QA](roles/qa.md)" in index
    assert "| Role | Launch |" in page
    assert "[Launch](claude://cowork/new?q=" in page
    assert "[QA](roles/qa.md)" in page
    assert len(index) < len(page)


def test_build_index_with_launch_path_writes_no_page_when_no_role_has_a_prompt(tmp_path: Path):
    roles_root = tmp_path / "roles"
    roles_root.mkdir(parents=True)
    doc = _frontmatter.ParsedDoc(
        frontmatter={"id": "empty", "slug": "empty", "title": "Empty"},
        body="# Empty\n\nNo bootstrap prompt section at all.\n",
        path=roles_root / "empty.md",
    )
    _frontmatter.write(doc)
    out = tmp_path / "ROLES_INDEX.md"
    launch = tmp_path / "ROLES_LAUNCH.md"

    _index.build_index(roles_root, out, launch_path=launch)

    assert not launch.exists()
    assert "Launch links:" not in out.read_text(encoding="utf-8")

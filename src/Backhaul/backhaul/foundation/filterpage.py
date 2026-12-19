"""A self-contained HTML table with filters, for the lists a person browses (the work board and
the roadmap). Markdown can't filter, so these sit beside the markdown versions, which stay for
agent sessions and plain viewers.

The rows are written into the page, the script only hides them, and no server or network is
involved. What is selected lives in the URL fragment (`BOARD.html#client=DSS&q=border`), so a
link can open a page already filtered.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from . import filesafety


@dataclass(frozen=True)
class Link:
    text: str
    href: str


@dataclass(frozen=True)
class Filter:
    """One drop-down. A row passes when the chosen value is one of the space-separated tokens
    the row carries under `key`; the empty value means everything."""

    key: str
    label: str
    options: Sequence[tuple[str, str]]
    default: str = ""


@dataclass(frozen=True)
class Row:
    facets: dict[str, str]
    cells: Sequence["str | Link"]


_STYLE = """
:root { color-scheme: light dark; }
body { font: 14px/1.45 system-ui, sans-serif; margin: 1.5rem; }
nav { margin-bottom: 1rem; }
h1 { margin: 0 0 1rem; font-size: 1.4rem; }
.filters { display: flex; flex-wrap: wrap; gap: .75rem; align-items: center; margin-bottom: 1rem; }
select, input { font: inherit; padding: .2rem .35rem; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #8886; padding: .3rem .5rem; text-align: left; vertical-align: top; }
th { position: sticky; top: 0; background: Canvas; }
"""

_SCRIPT = """
const selects = [...document.querySelectorAll('select[data-key]')];
const search = document.getElementById('q');
const rows = [...document.querySelectorAll('tbody tr')];
const count = document.getElementById('count');
function apply() {
  const q = search.value.trim().toLowerCase();
  let shown = 0;
  for (const row of rows) {
    const ok = selects.every(s => !s.value || (row.getAttribute('data-' + s.dataset.key) || '').split(' ').includes(s.value))
      && (!q || row.textContent.toLowerCase().includes(q));
    row.hidden = !ok;
    if (ok) shown++;
  }
  count.textContent = shown + ' of ' + rows.length;
}
function read() {
  const params = new URLSearchParams(location.hash.slice(1));
  for (const s of selects) {
    const value = params.has(s.dataset.key) ? params.get(s.dataset.key) : s.dataset.default;
    if (![...s.options].some(o => o.value === value)) s.add(new Option(value, value));
    s.value = value;
  }
  search.value = params.get('q') || '';
  apply();
}
function save() {
  const params = new URLSearchParams();
  for (const s of selects) if (s.value !== s.dataset.default) params.set(s.dataset.key, s.value);
  if (search.value) params.set('q', search.value);
  const hash = params.toString();
  apply();
  try { history.replaceState(null, '', hash ? '#' + hash : location.pathname); } catch (e) {}
}
for (const s of selects) s.addEventListener('change', save);
search.addEventListener('input', save);
window.addEventListener('hashchange', read);
read();
"""


def _cell(value: "str | Link") -> str:
    if isinstance(value, Link):
        return f'<a href="{html.escape(value.href)}">{html.escape(value.text)}</a>'
    return html.escape(value)


def render(
    *,
    project_name: str,
    title: str,
    nav: Sequence[Link],
    filters: Sequence[Filter],
    columns: Sequence[str],
    rows: Sequence[Row],
) -> str:
    """The whole page. Every value is escaped, so content text can't become markup."""
    esc = html.escape
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{esc(project_name)}: {esc(title)}</title>",
        f"<style>{_STYLE}</style>",
        "</head>",
        "<body>",
        f"<nav><b>{esc(project_name)}</b> — " + " · ".join(_cell(link) for link in nav) + "</nav>",
        f"<h1>{esc(title)}</h1>",
        '<div class="filters">',
    ]
    for f in filters:
        options = "".join(
            f'<option value="{esc(value)}"{" selected" if value == f.default else ""}>{esc(label)}</option>'
            for value, label in f.options
        )
        lines.append(
            f'<label>{esc(f.label)} <select data-key="{esc(f.key)}" data-default="{esc(f.default)}">{options}</select></label>'
        )
    lines += [
        '<input id="q" type="search" placeholder="Search" aria-label="Search">',
        '<span id="count"></span>',
        "</div>",
        "<table>",
        "<thead><tr>" + "".join(f"<th>{esc(c)}</th>" for c in columns) + "</tr></thead>",
        "<tbody>",
    ]
    for row in rows:
        facets = "".join(f' data-{esc(key)}="{esc(value)}"' for key, value in row.facets.items())
        lines.append(f"<tr{facets}>" + "".join(f"<td>{_cell(c)}</td>" for c in row.cells) + "</tr>")
    lines += ["</tbody>", "</table>", f"<script>{_SCRIPT}</script>", "</body>", "</html>"]
    return "\n".join(lines) + "\n"


def write(path: str | Path, content: str) -> None:
    filesafety.safe_write(path, content, overwrite=True)

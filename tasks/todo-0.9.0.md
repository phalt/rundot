# rundot 0.9.0 tasks

Plan: [tasks/plan-0.9.0.md](plan-0.9.0.md). Spec: [specs/SPEC-0.9.0.md](../specs/SPEC-0.9.0.md).

Every task is done test-first, in red-green slices, and also clears the standing bar:
- `make format`, `make ty`, `make lint-imports` and `make test` are clean, with 100% line and branch coverage
- the `## 0.9.0` section of `CHANGELOG.md`, copied to `docs/CHANGELOG.md`, covers anything user-visible
- no test opens a real browser, binds anything but `127.0.0.1` port 0, or reads or writes the real `~/.local/state`

---

## Task 1: Read `css` from the frontmatter

**Description:** `Runbook.css` is the frontmatter's `css` if it's a string, and `None` otherwise.

**Acceptance criteria:**
- [x] A string `css` is read as written
- [x] A missing `css`, or one that isn't a string, is `None`, and stays in the raw frontmatter for `check`

**Files likely touched:** `rundot/runbook.py`, `tests/test_runbook.py`

**Dependencies:** None

## Task 2: Check `css`

**Description:** `css` joins `CORE_KEYS`, so it isn't an unknown key. `check` warns, on its line, about a `css` that isn't a string, is absolute or has a `..` part, doesn't end in `.css`, or isn't a file relative to the runbook.

**Acceptance criteria:**
- [x] Each warning has a fixture in `tests/runbooks/css-warnings/` with exactly that one warning, and the runbook is still ok to run
- [x] Only the first warning that applies is reported
- [x] A `css` naming a file in the runbook's folder, or in a folder inside it, has no findings
- [x] `rundot run` runs a runbook with `css` as it would without it, and runs one whose `css` is missing after printing the warning

**Files likely touched:** `rundot/validate.py`, `tests/test_validate.py`, `tests/test_cli.py`, `tests/runbooks/`

**Dependencies:** Task 1

## Task 3: Link the stylesheet from the book page

**Description:** `page.html` gets `$css` after rundot.css's link. `page.book` fills it with `<link rel="stylesheet" href="/book/<name>/file/<css>">`, URL-encoded, when the runbook sets `css`. `page.library` leaves it empty.

**Acceptance criteria:**
- [x] A book with `css` links it straight after `/static/rundot.css`
- [x] A book without `css`, a book that can't be read, and the library index link only rundot's stylesheet
- [x] The book's name and the path are URL-encoded, and nothing in them can add markup
- [x] The server sends a runbook's `.css` file as `text/css`
- [x] End to end through the CLI's server, `tests/runbooks/css-example.md`'s page links its stylesheet, and fetching that link gets the file as `text/css`
- [x] The manual checklist passes

**Files likely touched:** `rundot/web/page.py`, `rundot/web/templates/page.html`, `tests/web/test_page.py`, `tests/web/test_server.py`, `tests/web/test_end_to_end.py`, `tests/runbooks/css-example.md`, `tests/runbooks/css-example.css`

**Dependencies:** Task 1

## Task 4: Docs, CHANGELOG and version

**Description:** Document `css` in `docs/runbook-format.md`, with the CSS variables and class names worth styling, and mention it in `docs/web.md`. Add `## 0.9.0` to `CHANGELOG.md` and copy it to `docs/CHANGELOG.md`. Bump the version to 0.9.0 in `pyproject.toml` and `uv.lock`.

**Acceptance criteria:**
- [x] `tests/test_docs.py` passes, with `css` in the format page's frontmatter example, and `zensical build --strict` is clean
- [x] Every class name and variable the docs list is in `rundot.css`
- [x] The CHANGELOG links to the new docs section

**Files likely touched:** `docs/runbook-format.md`, `docs/web.md`, `CHANGELOG.md`, `docs/CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `tests/test_docs.py`

**Dependencies:** Tasks 1–3

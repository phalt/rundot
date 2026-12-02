# rundot 0.8.1 tasks

Plan: [tasks/plan-0.8.1.md](plan-0.8.1.md). Spec: [specs/SPEC-0.8.1.md](../specs/SPEC-0.8.1.md).

Every task is done test-first, in red-green slices, and also clears the standing bar:
- `make format`, `make ty`, `make lint-imports` and `make test` are clean, with 100% line and branch coverage
- the `## 0.8.1` section of `CHANGELOG.md`, copied to `docs/CHANGELOG.md`, covers anything user-visible
- no test opens a real browser, binds anything but `127.0.0.1` port 0, or reads or writes the real `~/.local/state`

---

## Task 1: Copy a run block's output

**Description:** `page._block` wraps a run block's output in a `div.rd-output-wrap` with a `button.rd-copy[data-action="copy"]`, which is hidden while the output is. `rundot.js` copies the output's `textContent` with `navigator.clipboard.writeText` and shows Copied or Couldn't copy.

**Acceptance criteria:**
- [ ] Every run block has one Copy button by its output, and other blocks have none
- [ ] Copy isn't disabled by `controls()`, so it works in a busy tab and after a run
- [ ] The manual checklist's Copy items pass

**Files likely touched:** `rundot/web/page.py`, `rundot/web/static/rundot.js`, `rundot/web/static/rundot.css`, `tests/web/test_page.py`

**Dependencies:** None

## Task 2: Skip a run block

**Description:** Under `block_by_block`, an answer of `s` sends `BlockSkipped` and carries on. `BLOCK_QUESTION` becomes `Run this block? [y]es / [s]kip / [N]o`. Each run block's head gets a Skip button that answers `block` with `s`.

**Acceptance criteria:**
- [ ] `s` skips the block: `BlockSkipped` is sent, the backend isn't called, and the run carries on
- [ ] `y` still runs, and any other answer still aborts
- [ ] The transcript says `skipped` and `--json` gets `block_skipped` (already true for `BlockSkipped`)
- [ ] End to end through the CLI's `start_run`, skipping a block finishes the run `ok` without it running
- [ ] Skip is enabled exactly when ▶ is

**Files likely touched:** `rundot/runner.py`, `rundot/web/hub.py`, `rundot/web/page.py`, `rundot/web/static/rundot.js`, `rundot/web/static/rundot.css`, `tests/test_runner.py`, `tests/web/test_page.py`, `tests/web/test_end_to_end.py`

**Dependencies:** None

## Task 3: Skip step after a run stops

**Description:** `RunState.skipped` and `StateRecorder(skipped=…)`. `run(..., skipped=())` and `Overview.skipped`, written as `skipped_steps`. The transcript's resume line lists them. The hub takes `how` instead of `resume`, and `/run` reads `skip`. The CLI's `start_run` resumes at the next step for `skip`. The failed banner gets Skip step, and the page marks skipped steps `↷`.

**Acceptance criteria:**
- [ ] `skipped` round-trips through `RunState` save and load; a file without it loads with none
- [ ] `StateRecorder` carries `skipped` into every save
- [ ] `Overview.skipped` is in its JSON as `skipped_steps`
- [ ] A resumed transcript lists skipped steps on its resume line, and doesn't when there are none
- [ ] `/run` with `"skip": true` and `"resume": true` starts a skip; `skip` that isn't a bool, or `skip` without `resume`, is a 400
- [ ] End to end: after a failure in step 2 of 3, skip resumes at step 3 and finishes `ok`, step 2's blocks don't run again, and the overview has `skipped_steps: [1]`
- [ ] Skip with no saved run, or after the last step stopped, shows an error and runs nothing
- [ ] `rundot run --resume` resumes at the step after one skipped in the browser

**Files likely touched:** `rundot/state.py`, `rundot/runner.py`, `rundot/jsonlines.py`, `rundot/transcript.py`, `rundot/web/hub.py`, `rundot/web/server.py`, `rundot/web/templates/book.html`, `rundot/web/static/rundot.js`, `rundot/cli.py`, and their tests

**Dependencies:** Task 2

## Task 4: Docs and CHANGELOG

**Description:** Document Copy, Skip and Skip step in `docs/web.md`, and `skipped_steps` in `docs/cli.md`. Add `## 0.8.1` to `CHANGELOG.md` and copy it to `docs/CHANGELOG.md`. Bump the version.

**Acceptance criteria:**
- [ ] `tests/test_docs.py` passes, and `zensical build --strict` is clean
- [ ] The CHANGELOG links to the new docs sections

**Files likely touched:** `docs/web.md`, `docs/cli.md`, `CHANGELOG.md`, `docs/CHANGELOG.md`, `pyproject.toml`

**Dependencies:** Tasks 1–3

# Spec: rundot 0.8.1

Status: approved (2026-12-02)
Version target: 0.8.1

This builds on [SPEC-0.8.0.md](SPEC-0.8.0.md) and the specs before it. Anything not mentioned here is unchanged.

## Objective

Two small additions to `rundot web`:

1. **Copy a block's output.** Each run block's output has a **Copy** button that puts the output, as shown, on the clipboard.
2. **Skip.** Whenever a run block is waiting for ▶, a **Skip** button beside it skips that block, as `rundot run --step`'s `[s]kip` does. When a run stops part way, the failed banner also offers **Skip step**, which resumes at the start of the next step.

The runbook format doesn't change.

### User stories

- As a newcomer, a block printed a token or a URL that I need elsewhere. I click **Copy** under its output and paste it.
- As a newcomer re-running a setup guide, I already have Homebrew installed, so I click **Skip** on the "install Homebrew" block and carry on.
- As Paul, a step failed because of something I'll fix later and doesn't block the rest. I click **Skip step** and the run carries on from the next step.

## Decisions

1. **Copy copies the output as shown:** every line, stdout and stderr in the order printed, with secrets already masked (the server never sends them). It uses `navigator.clipboard.writeText`; `http://127.0.0.1` is a secure context, so the Clipboard API is available. Nothing is sent to the server.
2. **Copy sits in the output's top-right corner** and only shows while the output does, so a block with no output has no button. After a copy it reads **Copied** for 1.5s. If the clipboard refuses, it reads **Couldn't copy**. Copy works on any block with output, including in a tab that's busy or a run that's ended, because copying doesn't answer anything.
3. **Skip is one run block.** The ▶ prompt (`BLOCK_QUESTION`) takes three answers: `y` runs the block, `s` skips it, and anything else aborts, as today. A skipped block sends `BlockSkipped`, so its footer says `↷ skipped`, the transcript says `skipped` and `--json` gets `block_skipped`, all of which already exist for `--step`. The question's text becomes `Run this block? [y]es / [s]kip / [N]o`.
4. **Skip is offered only where ▶ is.** It's enabled exactly when ▶ is, on the live run block, in the tab that started the run. Confirm and input blocks have no Skip. A confirm already has Done, and later blocks may need an input's value.
5. **A skipped block isn't remembered.** It isn't saved in the run's state. A **Retry step** that resumes in its step asks about it again, as resuming after `--step` does.
6. **Skip step is on the failed banner,** beside **Retry step** and **Start over**, whenever the run stopped in a step (`failed`, `aborted`, `interrupted` or `needs_human_input`) that isn't the last. It resumes at block 0 of the next step, as **Retry step** does one step later.
7. **A skipped step is remembered.** The saved run state gets `skipped`, the indices of steps skipped this way, and it's carried forward as the run goes on. It's optional in the file and defaults to none, so 0.8.0 state still loads and `VERSION` doesn't change. A run that finishes `ok` deletes state as it does today.
8. **The overview says which steps were skipped,** as `Overview.skipped` (indices) and `"skipped_steps"` in its JSON. The page marks those headings `↷` rather than `✓`, and their run blocks' footers say `↷ step skipped` rather than `done in an earlier run`, since a block may have run before the step stopped. A transcript's resume line lists them: `--- resumed at "Deploy", from the run at 2026-12-02T10:00:00+00:00 (skipped "Check")`.
9. **Skip step is web-only,** like the banner buttons it sits beside. `rundot run --resume` honours state that a web Skip step saved (it resumes at the next step), and prints nothing new.
10. **The server's `/run` body gets `"skip": true`,** which needs `"resume": true` too. Anything else is a 400, as an invalid body is today. With nothing saved to resume, or nothing after the step it stopped in, the run doesn't start, and the page's error banner says why.

## The page

```
┌ sh ─────────────────────────────────── [Skip] [▶] ┐
│ brew install jq                                    │
├────────────────────────────────────────── [Copy] ─┤
│ ==> Downloading jq…                                │
└ ✓ exit 0 · 2.1s ───────────────────────────────────┘

┌ A block failed at “Check”, with exit 1. ───────────┐
│ [Retry step] [Skip step] [Start over]              │
└────────────────────────────────────────────────────┘
```

**Skip** is a secondary button, like **Stop**, so ▶ stays the obvious action. **Copy** is small and muted, in the style of the block's language label.

## Changes by module

- `runner`: with `block_by_block`, `s` sends `BlockSkipped` and carries on. `run(..., skipped=())` passes the skipped step indices through to `Overview.skipped`.
- `state`: `RunState.skipped`, saved and loaded, optional. `StateRecorder(..., skipped=())` carries it into every save.
- `jsonlines`: `overview` gets `skipped_steps`.
- `transcript`: the resume line lists skipped steps.
- `web.hub`: `start(path, start_run, how, tab=…)`, where `how` is `"restart" | "resume" | "skip"`, replacing the `resume` bool. `StartRun` takes `how` too.
- `web.server`: `/run` reads `skip`.
- `web.page`: Skip button in a run block's head, and an output wrapper with Copy. Skip step on the failed banner.
- `cli`: `_web_start_run` handles `skip`. It loads the stopped run, refuses if there's no next step, and resumes at `(step + 1, 0)` with `skipped` grown by that step.
- `rundot.js` and `rundot.css`: Copy and Skip handlers and styles, and `↷` for skipped steps.

## Documentation

- `docs/web.md`: Copy, Skip and Skip step.
- `docs/cli.md`: the `--json` `overview` event's `skipped_steps`.
- `CHANGELOG.md` `## 0.8.1`, copied to `docs/CHANGELOG.md`.

## Testing strategy

As in 0.8.0: Python is test-first with 100% line and branch coverage; no test opens a real browser. The page's HTML is tested in `tests/web/test_page.py`, the skip paths end to end through the CLI's `start_run` in `tests/web/test_end_to_end.py`, and the JS against the manual checklist in the plan.

## Out of scope for 0.8.1

- Copying a block's code, or the whole run's output.
- Skip in the resume banner shown when a page opens on a stopped run (it has Resume and Start over only).
- Skipping confirm or input blocks, or a whole step before it has stopped.
- Skip step in the terminal.

## Open questions

None.

# Implementation Plan: rundot 0.8.1

Status: draft (2026-12-02)
Spec: [specs/SPEC-0.8.1.md](../specs/SPEC-0.8.1.md)
Tasks: [tasks/todo-0.8.1.md](todo-0.8.1.md)

## Overview

Three small slices on the 0.8.0 web runner, then docs. Copy is front end only. Skip reuses `--step`'s `BlockSkipped`. Skip step reuses resume, one step later, with the skipped steps saved in state so the page can show them.

## Architecture decisions

- **Skip is an answer, not a new prompt.** `BLOCK_QUESTION` gets a third answer, `s`, so the hub, `WebPrompter` and `/answer` don't change: the page answers `block` with `s`.
- **Skip step is a way to resume.** The hub's `resume: bool` becomes `how: "restart" | "resume" | "skip"`, and only the CLI's `start_run` knows what `skip` means. `rundot.web` still never imports `state`.
- **Skipped steps live in `RunState`,** as an optional field, so no state version bump. The runner only passes them through to `Overview`, so it stays ignorant of state.
- **The JS stays one file with no build step.** Copy needs no server round trip.

## Task list

1. Copy a run block's output
2. Skip a run block
3. Skip step after a run stops
4. Docs and CHANGELOG

## Manual checklist

In Chromium, on `examples/hello.md` and a runbook with a failing middle step:

- [ ] Copy appears only once a block has output, and pastes exactly what's shown, stderr lines included
- [ ] Copy shows Copied, then goes back to Copy
- [ ] Copy works in a second (busy) tab and after the run ends
- [ ] Skip is enabled only with ▶, and a skipped block shows `↷ skipped`
- [ ] Skip step shows on the failed banner, not when the last step failed, and the run carries on at the next step
- [ ] The skipped step's heading shows `↷` after Skip step, after a reload, and after a later Retry step
- [ ] `rundot run --resume` in the terminal resumes past a step skipped in the browser
- [ ] Skip step past an input block the run never reached enables that block's field, and the run finishes once it's answered
- [ ] A skipped step's run blocks say `↷ step skipped`

## Risks

- **Clipboard permissions.** Some browsers refuse `writeText` without a user gesture. It's only called in the click handler, and a refusal shows **Couldn't copy**.
- **Old state files.** `skipped` is optional, and a test loads 0.8.0-shaped state.

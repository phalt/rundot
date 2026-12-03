# Implementation Plan: rundot 0.9.0

Status: draft (2026-12-03)
Spec: [specs/SPEC-0.9.0.md](../specs/SPEC-0.9.0.md)
Tasks: [tasks/todo-0.9.0.md](todo-0.9.0.md)

## Overview

One new frontmatter key. The parser reads it, `check` checks it, and the book page links it. The server already serves a runbook's own files, so no route changes.

## Architecture decisions

- **No new route.** `/book/<name>/file/` already serves files next to the runbook, with the right type, and refuses paths that leave its folder.
- **The page links the path as written.** It doesn't check it again. `check` reports a bad path, and the file route refuses one outside the runbook's folder, so a bad path at worst fails to load.
- **Each runbook names its own stylesheet.** Books in one library can look different, and books that share one each set `css: team.css`.

## Task list

1. Read `css` from the frontmatter
2. Check `css`
3. Link the stylesheet from the book page
4. Docs, CHANGELOG and version

## Manual checklist

In Chromium, on `tests/runbooks/css-example.md`:

- [ ] The title takes the stylesheet's colour
- [ ] The stylesheet is sent as `text/css`
- [ ] No Content-Security-Policy violation or console error
- [ ] A runbook without `css` links only rundot's stylesheet

## Risks

- **Class names become an interface.** Once the docs list them, renaming one breaks someone's stylesheet. The CHANGELOG says when one changes.
- **A missing stylesheet stops `rundot run` too.** It's a `check` error, and `rundot run` checks first, so a runbook copied without its stylesheet doesn't run in the terminal either. The error says which file is missing.

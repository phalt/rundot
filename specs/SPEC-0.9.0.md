# Spec: rundot 0.9.0

Status: approved (2026-12-03)
Version target: 0.9.0

This builds on [SPEC-0.8.1.md](SPEC-0.8.1.md) and the specs before it. Anything not mentioned here is unchanged.

## Objective

A runbook can style its `rundot web` page with its own stylesheet. A new frontmatter key, `css`, names a `.css` file relative to the runbook. The page loads it after rundot's own stylesheet, so its rules win.

### User stories

- As Paul, I want my production runbooks to look different from the staging ones at a glance. I set `css: prod.css`, which makes the title red, and every production book's page shows it.
- As a team lead, I keep one `team.css` in our runbook library with our colours, and each book sets `css: team.css`.

## Decisions

1. **`css` is a path relative to the runbook,** as a relative image path in its body is. The existing `GET /book/<name>/file/<path>` route serves it. That route already refuses `..`, absolute paths and symlinks that leave the runbook's folder, and sends the type `mimetypes` guesses, which is `text/css` for `.css`.
2. **The book page links it after `/static/rundot.css`,** as `<link rel="stylesheet" href="/book/<name>/file/<css>">`. The path is URL-encoded as the book's name is. A rule in it beats a rundot rule of the same specificity. The library index doesn't link it.
3. **The Content-Security-Policy doesn't change.** `default-src 'self'` lets the stylesheet load, and lets it use fonts and images from the runbook's folder by a relative `url()`. It blocks anything from another site, such as an `@import` of a web font.
4. **`check` warns about a broken `css`,** on the `css` line. Only the first that applies is reported:

    | When `css` | The warning |
    |---|---|
    | isn't a string | `css must be a string` |
    | is absolute, or has a `..` part | `css must be a path relative to the runbook's folder, with no ..` |
    | doesn't end in `.css` | `css must end in .css` |
    | isn't a file, relative to the runbook | `css 'theme.css' isn't a file in the runbook's folder` |

5. **`rundot run` ignores it.** The parser reads it into `Runbook.css`, and only the page uses it. A broken `css` is a warning, not an error, so the runbook still runs, in the terminal and in the browser, where its page is unstyled.
6. **The docs list the class names worth styling,** and the CSS variables on `:root` that set the page's colours and fonts, so a stylesheet has stable names to aim at.

## The page

The book page's head, for `css: styles/prod.css` in `release.md`:

```html
<link rel="stylesheet" href="/static/rundot.css">
<link rel="stylesheet" href="/book/release/file/styles/prod.css">
<script type="module" src="/static/rundot.js"></script>
```

## Changes by module

- `runbook`: `Runbook.css: str | None`, which is `None` when the key is missing or isn't a string.
- `validate`: `css` joins `CORE_KEYS`, and `check` reports the four warnings above.
- `web.page`: `book` puts the stylesheet's link in `page.html`'s new `$css`. `library` leaves it empty.
- `web/templates/page.html`: `$css` straight after rundot.css's link.
- `web.server`: no change.

## Documentation

- `docs/runbook-format.md`: `css` in the frontmatter example and table, and a section, "Your own styles", under "In the browser", with the variables and class names worth styling.
- `docs/web.md`: the page section says a runbook can set `css`.
- `CHANGELOG.md` `## 0.9.0`, copied to `docs/CHANGELOG.md`.

## Testing strategy

As in 0.8.1: test-first, with 100% line and branch coverage, and no test opens a real browser. Parsing is tested in `tests/test_runbook.py`. Each `css` warning has a fixture in `tests/runbooks/css-warnings/`. The link is tested in `tests/web/test_page.py`, and serving the file as `text/css` in `tests/web/test_server.py`. End to end, `tests/runbooks/css-example.md` and its stylesheet go through the CLI's server in `tests/web/test_end_to_end.py`. The plan's manual checklist covers a real browser.

## Out of scope for 0.9.0

- More than one stylesheet per runbook.
- A stylesheet for the library index.
- A stylesheet from a URL, or a `<style>` tag in a runbook's body, which the sanitiser still removes.
- Scripts.

## Open questions

None.

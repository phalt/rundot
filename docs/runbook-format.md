# 📜 Runbook format

A runbook is a markdown file. Frontmatter at the top sets it up, each `##` heading is a step, and code blocks marked for rundot are shown, paused on, or run. Everything else is documentation.

Run `rundot check` on a runbook to find anything wrong with it.

## Frontmatter

YAML between `---` lines at the top of the file:

```yaml
---
title: Release my-package                    # required
description: Release a new version.          # optional
output_path: logs/release-<VERSION>.md       # optional
python: uv run python                        # optional
css: release.css                             # optional
step: true                                   # optional, default false
inputs:                                      # optional
  - name: VERSION                            # required
    description: The version to release, e.g. 1.2.0   # required
    pattern: '^\d+\.\d+\.\d+$'               # optional
  - name: PUBLISH_TOKEN
    description: Token for the package index
    secret: true                             # optional, default false
---
```

| Key | What it does |
|---|---|
| `title` | The runbook's name, shown when it runs. Required. |
| `description` | What it's for, shown by [`rundot library`](cli.md#rundot-library). |
| `output_path` | Where to keep a [transcript](#transcript) of each run. |
| `python` | The command that runs [Python blocks](#python-blocks). |
| `css` | A stylesheet for the runbook's page in [`rundot web`](web.md). See [Your own styles](#your-own-styles). |
| `step` | `true` to ask before each `run` block, as [`--step`](cli.md#-step) does, without having to pass it. `--no-step` turns it off for one run. |
| `inputs` | Values to ask for. See [Inputs](#inputs). |

Any other key is a `check` warning, so a typo like `ouput_path` gets noticed.

## Inputs

Values a runbook needs each time it runs, such as the version being released.

| Key | What it does |
|---|---|
| `name` | Required, in UPPER_SNAKE_CASE, e.g. `VERSION`. |
| `description` | Required. Shown when rundot asks for it. |
| `pattern` | A regular expression the whole value must match, e.g. `'^\d+\.\d+\.\d+$'`. |
| `secret` | `true` for passwords and tokens. See [Secrets](#secrets). |
| `default` | Used if you press enter. See [Defaults](#defaults). |
| `choices` | The only values accepted. See [Choices](#choices). |

rundot collects every input before the first step:

1. If an environment variable with the input's name is set, it's used: `VERSION=1.2.0 rundot RELEASING.md` doesn't ask. An empty variable counts as not set.
2. Otherwise rundot asks for it.

A typed answer that doesn't fit the input's `pattern` or `choices` is asked for again. A value from the environment that doesn't fit stops rundot before anything runs.

### Using inputs

Every input is an environment variable in every `run` block: `$VERSION` in shell, `os.environ["VERSION"]` in Python.

An input that isn't secret can also be written as a placeholder, `<VERSION>`, in `run`, `docstring` and `confirm` blocks and in `output_path`. rundot fills it in. The rest of the runbook is never changed.

A placeholder that isn't a declared input is a `check` error, and an input nothing uses, as `<VERSION>` or `$VERSION`, is a warning.

!!! warning "Placeholders are filled in as plain text"
    If someone enters `1.2.0; rm -rf ~` for `<VERSION>`, that's what the block runs. Give inputs used in commands a `pattern`.

### Defaults

```yaml
inputs:
  - name: BRANCH
    description: The branch to release from
    default: main
```

```
BRANCH (The branch to release from) [main]:
```

Pressing enter takes `main`. The environment still comes first, and a default must still match the input's `pattern`.

Quote a default YAML would read as something other than text, such as `default: '1.10'`, which would otherwise be the number `1.1`. A secret can't have a default.

### Choices

```yaml
inputs:
  - name: FE_SET
    description: Which frontend set to rebuild
    choices: [comms, billing, all]
    default: comms
```

```
FE_SET (Which frontend set to rebuild) [comms] (comms, billing, all): everything
FE_SET must be one of: comms, billing, all
```

Type the choice itself, not its number. Choices are compared exactly, so `Comms` isn't `comms`. A default must be one of the choices, every choice must match the `pattern` if there is one, and a secret can't have choices.

### Secrets

An input with `secret: true` is never shown or saved:

- Its prompt hides what's typed.
- It's never a placeholder. Read it as `$PUBLISH_TOKEN`; writing `<PUBLISH_TOKEN>` is a `check` error.
- Its value is shown as `****` in block output and the transcript.
- `rundot --dry` doesn't ask for it.

```sh
uv publish --token "$PUBLISH_TOKEN"
```

!!! note
    rundot spots a secret by its exact value, one line at a time. A command that encodes it, or splits it across lines, can still reveal it. Pass secrets to commands rather than printing them.

### Input blocks

Some values only exist part way through a run, like the number GitHub gives a pull request you've just opened. An `input` block asks for one when the run reaches it:

````markdown
## Open the pull request

```confirm
Open a pull request for <VERSION> on GitHub.
```

```input
name: PR
description: The number GitHub gave the pull request
pattern: '^\d+$'
```

```sh run
gh pr merge <PR>
```
````

It takes the same keys as a frontmatter input, and works the same from then on.

- Using it before the block, or in `output_path`, is a `check` error.
- `rundot --dry` doesn't ask for it, and shows `<PR>` as written.

A one-time code is a good use of a secret input block:

````markdown
```input
name: OTP
description: The code from your authenticator app
pattern: '^\d{6}$'
secret: true
```

```sh run
npm publish --otp "$OTP"
```
````

## Steps

Each `##` heading starts a step, named by its text. `###` and smaller headings are just text inside the step.

A block before the first `##` heading is a `check` error.

## Blocks

The first word of a code block's opening line is its language. A second word of `run` makes rundot run it.

| Block | What rundot does |
|---|---|
| ```` ```docstring ```` | Shows the text. |
| ```` ```confirm ```` | Shows the text and waits for `y`. Any other answer ends the run. |
| ```` ```input ```` | Asks for an input. See [Input blocks](#input-blocks). |
| ```` ```sh run ```` | Runs it. See [Run blocks](#run-blocks). |
| ```` ```mermaid ```` | Nothing. [`rundot web`](web.md) draws it as a diagram. See [Diagrams](#diagrams). |
| Anything else, e.g. ```` ```sh ```` | Nothing. It's documentation. |

So a plain ```` ```sh ```` block shows a command without rundot running it.

````markdown
```docstring
Releasing <VERSION>. This takes a few minutes.
```

```confirm
Create a GitHub release from tag <VERSION>, then come back here.
```
````

### Run blocks

rundot shows each block's output as it's printed. Exit code `0` carries on; anything else stops the run.

Every block runs with rundot's environment and every input, plus:

- `RUNDOT_RUNBOOK_DIR`, the folder the runbook is in
- `PYTHONUNBUFFERED=1`, so Python output isn't held back
- `PAGER=cat` and `GIT_PAGER=cat`, so nothing waits in a pager

Run `rundot backends` to see which languages you can use, or add your own with [backends](backends.md).

#### Where blocks run

Blocks run in the folder you run rundot from, not the runbook's folder. So one runbook can work on whichever project you're in:

```sh
cd ~/Projects/website
rundot ~/runbooks/update-deps.md
```

Use `$RUNDOT_RUNBOOK_DIR` for files kept next to the runbook:

```sh
cp "$RUNDOT_RUNBOOK_DIR/templates/pull-request.md" .github/
```

Each block is its own process, so a `cd` or `export` is gone by the next block. Keep commands that need them together.

#### Shell blocks

`sh`, `bash` or `shell`. Each block is one `bash` script that stops at the first failing command, as if it began with `set -eo pipefail`. `check` finds syntax errors, and [shellcheck](install.md#optional-shellcheck) warnings if it's installed.

#### Python blocks

`python` or `py`. Each block is its own script, run with the Python rundot runs on, so only the standard library is available. To use another interpreter or your project's dependencies, set `python`:

```yaml
python: uv run python
```

`check` compiles each block with rundot's own Python, so syntax only a newer Python understands isn't caught.

#### Blocks that ask questions

A block can still ask on the terminal, the way `git` and `ssh` ask for a password. But output is shown a line at a time, so a question with no newline after it isn't shown until you answer. Use [inputs](#inputs) for values instead.

## In the browser

[`rundot web`](web.md) shows the whole runbook, not just its blocks.

### Raw HTML

HTML in a runbook renders as it does on GitHub. Tags and attributes GitHub allows, such as `<details>`, `<summary>`, `<kbd>` and `<img width>`, are kept. Everything else is removed, including `<script>`, `<style>`, `<iframe>`, `<form>`, every `on…` attribute and any link that isn't `http`, `https`, `mailto` or relative.

```html
<details>
<summary>Why this step exists</summary>

The old release script skipped it, and 1.1.0 shipped without a changelog.

</details>
```

Images with a relative path are served from the runbook's folder. A path that leaves it isn't served.

### Your own styles

Set `css` to style the runbook's page with a stylesheet of your own. For example, give your production runbooks a red title:

```yaml
css: prod.css
```

```css
.rd-title { color: #f87171; }
```

- The path is relative to the runbook, and must stay inside its folder. `check` reports a `css` that is absolute, has a `..`, doesn't end in `.css`, or isn't there. As with any other `check` error, `rundot run` and `rundot web` then won't start the runbook.
- The page loads it after rundot's own stylesheet, so your rule wins over rundot's when the two are equally specific.
- It can use fonts and images from the runbook's folder with a relative `url()`. It can't load anything from the internet, because the page's [Content-Security-Policy](web.md#security) only allows files from `rundot web` itself.
- `rundot run` doesn't use the stylesheet.

The page's colours and fonts are CSS variables, so a few lines can restyle the whole page:

```css
:root {
  --accent: #f59e0b;
  --sans: Georgia, serif;
}
```

| Variable | What it sets |
|---|---|
| `--bg`, `--bg-2` | The page's background, and the header's |
| `--panel` | The background of blocks, code and the inputs form |
| `--fg`, `--fg-2`, `--fg-3` | Text, then quieter text such as the description, then the quietest, such as labels |
| `--line`, `--line-2` | Borders |
| `--accent` | Links, ▶ and ✓ |
| `--blue` | Step counts, and the border of the block the run is waiting on |
| `--amber` | The label on confirm blocks, and the banner for a run you can resume |
| `--red` | Failures and errors |
| `--sans`, `--mono` | The fonts for text and for code |

Your rules can use these classes:

| Class | What it is |
|---|---|
| `.rd-header` | The band at the top, with the wordmark and **← Library** |
| `.rd-title` | The runbook's `title` |
| `.rd-description` | Its `description` |
| `.rd-inputs` | The inputs form, with an `.rd-field` for each input |
| `.rd-banner` | The banner that says a run stopped, failed or finished |
| `.rd-doc` | The runbook's body. Its headings, tables and code are plain HTML inside it. |
| `.rd-step-name`, `.rd-step-count`, `.rd-step-mark` | A step heading's name, its `n/total`, and its ✓ or ✗ |
| `.rd-block` | A block. Its `data-kind` is `run`, `confirm`, `docstring` or `input`, and a run block has `data-lang` too. |
| `.rd-active` | On the block the run is waiting on |
| `.rd-play`, `.rd-skip`, `.rd-copy` | A run block's ▶, **Skip** and **Copy** buttons |
| `.rd-output` | A run block's output. Each line it wrote to stderr is an `.rd-stderr`. |
| `.rd-footer` | The line under a run block that says how it ended, with `.rd-ok` or `.rd-fail` |
| `.rd-page-footer` | The links at the foot of the page |

### Diagrams

A ```` ```mermaid ```` block is drawn as a diagram, as GitHub draws it, with [Pele](https://pele.run). Pele ships inside rundot, so diagrams draw offline. A diagram Pele can't draw stays as code, with its error under it.

````markdown
```mermaid
flowchart LR
  A[Write the runbook] --> B{Does it run?}
  B -- yes --> C[Ship it]
  B -- no --> D[Fix it]
```
````

`rundot run` leaves mermaid blocks alone, like any other block it doesn't run.

## Resuming a run

A run that stops part way can be resumed at the step it stopped in, so the steps already done aren't run again. See [Resuming a run](cli.md#resuming-a-run) for how to resume one.

- **Where it's kept.** rundot notes where each run has got to in `$XDG_STATE_HOME/rundot/runs/`, or `~/.local/state/rundot/runs/` if that isn't set. Nothing is written to your project. A run is known by its runbook and the directory its blocks run in, so the same runbook run in two projects is resumed separately.
- **When.** It's noted as each step starts, so even a run that was killed outright can be resumed. It's deleted when the run finishes ok. `--dry` never reads or writes it, and a run you decline at `Start?` leaves the last one as it was.
- **What's kept.** Plain input values, from the frontmatter and from `input` blocks, are kept and used again, after the environment. Secrets are never kept: they're read from the environment or asked for again.
- **Where it resumes.** At the start of the step the run stopped in, so a step is always run whole. Its `confirm` blocks are asked again. The one exception is a run stopped under [`--no-input`](cli.md#-no-input) at a `confirm` or an `input` block, which carries on at that block: the `confirm` counts as done, and the `input` is read from the environment.
- **A skipped step.** [Skip step](web.md#when-a-block-fails) in `rundot web` resumes at the start of the next step. The skipped step is saved, so a later resume in the browser or the terminal still counts it as skipped, not done.
- **A changed runbook.** If a step that's done has changed since, or the step it resumes at has a new name, rundot warns and still offers to resume. If the runbook now has fewer steps, it starts over.

## Transcript

Set `output_path`, and each run is added to the end of that file, so a failed attempt and the rerun that fixed it are both kept:

```yaml
output_path: logs/release-<VERSION>.md
```

A relative path is relative to the folder you run rundot from. Missing folders are created, and `--dry` runs aren't recorded.

```
--- rundot RELEASING.md @ 2026-10-12T15:11:27+01:00
--- inputs: VERSION=1.2.0 PUBLISH_TOKEN=****

=== Run the tests ===
    make test
<everything make test printed>
exit 0 (4.2s)

=== Publish on GitHub ===
confirm: Create a GitHub release from tag 1.2.0. -> yes

=== Publish to PyPI ===
input: OTP=****
    uv publish --token "$PUBLISH_TOKEN"
skipped

--- finished: ok (3m12s)
```

The last line says how the run ended:

| Last line | When |
|---|---|
| `--- finished: ok (3m12s)` | Every step ran. |
| `--- finished: failed at "<step>" (exit N)` | A block exited with N. |
| `--- finished: aborted at "<step>"` | A `confirm` wasn't answered `y`, or you quit with [`--step`](cli.md#-step). |
| `--- finished: interrupted at "<step>"` | You pressed Ctrl-C. |
| `--- finished: needs human input at "<step>"` | Under `--no-input`, the run reached a `confirm`, or an `input` block with no value. |

A [resumed run](#resuming-a-run) has one more line at the top, saying which step it resumed at and which run it resumed:

```
--- rundot RELEASING.md @ 2026-10-12T15:20:03+01:00
--- resumed at "Publish to PyPI", from the run at 2026-10-12T15:11:27+01:00
--- inputs: VERSION=1.2.0 PUBLISH_TOKEN=****
```

If steps were skipped with [Skip step](web.md#when-a-block-fails), the line ends by naming them: `(skipped "Run the tests")`.

## Known limits

- **bash on macOS** is version 3.2, which can't spot an unclosed heredoc (`cat <<EOF` with no `EOF`).
- **Windows** isn't supported.

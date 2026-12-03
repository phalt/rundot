"""Tests for runbook parsing."""

import re
import textwrap
from pathlib import Path

import pytest

from rundot import runbook
from rundot.inputs import Input

RUNBOOKS = Path(__file__).parent / "runbooks"


def write_runbook(tmp_path: Path, text: str) -> Path:
    """Write a dedented runbook into tmp_path and return its path."""
    path = tmp_path / "runbook.md"
    path.write_text(textwrap.dedent(text))
    return path


def test_read_frontmatter_returns_yaml_mapping(tmp_path):
    """The YAML between the --- lines is returned as a mapping."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        title: Release
        description: Ship it.
        ---

        ## Step
        """,
    )

    assert runbook.read_frontmatter(path) == {"title": "Release", "description": "Ship it."}


def test_read_frontmatter_never_reads_past_closing_fence(tmp_path):
    """Nothing after the closing --- is decoded, so a body that would fail to parse doesn't matter."""
    path = tmp_path / "runbook.md"
    path.write_bytes(b"---\ntitle: Release\n---\n\n## Step\n\xff\xfe\n")
    with pytest.raises(UnicodeDecodeError):
        path.read_text(encoding="utf-8")  # guard: the body really is unreadable

    assert runbook.read_frontmatter(path) == {"title": "Release"}


def test_read_frontmatter_is_read_only(tmp_path):
    """Backends get the frontmatter, so it can't be changed through the mapping."""
    path = write_runbook(tmp_path, "---\ntitle: Release\n---\n")

    frontmatter = runbook.read_frontmatter(path)

    with pytest.raises(TypeError):
        frontmatter["title"] = "Changed"  # ty: ignore[invalid-assignment]


def test_read_frontmatter_without_frontmatter_is_empty(tmp_path):
    """A file that doesn't start with --- has no frontmatter."""
    path = write_runbook(tmp_path, "## Step\n")

    assert runbook.read_frontmatter(path) == {}


def test_read_frontmatter_with_empty_frontmatter_is_empty(tmp_path):
    """Nothing between the --- lines is an empty mapping, not an error."""
    path = write_runbook(tmp_path, "---\n---\n\n## Step\n")

    assert runbook.read_frontmatter(path) == {}


def test_read_frontmatter_rejects_unclosed_frontmatter(tmp_path):
    """An opening --- with no closing --- is an error."""
    path = write_runbook(tmp_path, "---\ntitle: Release\n\n## Step\n")

    with pytest.raises(runbook.RunbookError, match="no closing ---"):
        runbook.read_frontmatter(path)


def test_read_frontmatter_rejects_invalid_yaml_with_file_line(tmp_path):
    """YAML errors give the line in the file, not the line within the frontmatter."""
    path = write_runbook(tmp_path, "---\ntitle: Release\n  bad: indent\n---\n")

    with pytest.raises(runbook.RunbookError, match="line 3"):
        runbook.read_frontmatter(path)


def test_read_frontmatter_rejects_yaml_with_unreadable_characters(tmp_path):
    """Characters YAML refuses to read are an error too, even though YAML gives no line for them."""
    path = write_runbook(tmp_path, "---\ntitle: \x07\n---\n")

    with pytest.raises(runbook.RunbookError, match="frontmatter isn't valid YAML"):
        runbook.read_frontmatter(path)


def test_read_frontmatter_rejects_yaml_that_is_not_a_mapping(tmp_path):
    """Frontmatter has to be a mapping of keys to values."""
    path = write_runbook(tmp_path, "---\n- title\n- Release\n---\n")

    with pytest.raises(runbook.RunbookError, match="must be a YAML mapping"):
        runbook.read_frontmatter(path)


def test_read_frontmatter_reports_line_that_is_not_utf8(tmp_path):
    """Bytes that aren't UTF-8 in the frontmatter are an error naming the line."""
    path = tmp_path / "runbook.md"
    path.write_bytes(b"---\ntitle: \xff\n---\n")

    with pytest.raises(runbook.RunbookError, match="line 2 isn't valid UTF-8"):
        runbook.read_frontmatter(path)


def test_parse_names_steps_after_h2_headings(tmp_path):
    """Each ## heading starts a step named after the heading text."""
    path = write_runbook(
        tmp_path,
        """\
        ## Bump the version

        ## Publish it ##
        """,
    )

    parsed = runbook.parse(path)

    assert [step.name for step in parsed.steps] == ["Bump the version", "Publish it"]


def test_parse_keeps_steps_with_no_blocks(tmp_path):
    """A step that's only prose is still a step."""
    path = write_runbook(tmp_path, "## Read this\n\nJust prose.\n")

    parsed = runbook.parse(path)

    assert parsed.steps == (runbook.Step(name="Read this", line=1, blocks=()),)


def test_parse_reads_docstring_confirm_and_run_blocks(tmp_path):
    """The fence info string decides the block kind; run blocks keep their language."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ```docstring
        About to release.
        ```

        ```confirm
        Edit the changelog.
        ```

        ```sh run
        make release
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.steps[0].blocks == (
        runbook.Block(kind="docstring", language=None, content="About to release.\n", line=3),
        runbook.Block(kind="confirm", language=None, content="Edit the changelog.\n", line=7),
        runbook.Block(kind="run", language="sh", content="make release\n", line=11),
    )


def test_parse_ignores_fences_not_marked_run(tmp_path):
    """Plain fences are documentation, including ones in a language that has a backend."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ```sh
        make release
        ```

        ```toml
        version = "1.0.0"
        ```

        ```python
        print("hello")
        ```

        ```
        no info string
        ```

        ```run
        run is a language here, not a marker
        ```

            indented code
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.steps[0].blocks == ()


def test_parse_ignores_whitespace_and_words_after_run(tmp_path):
    """Only the first two words of the info string matter."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ```   bash   run   extra words
        make release
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.steps[0].blocks == (runbook.Block(kind="run", language="bash", content="make release\n", line=3),)


def test_parse_docstring_and_confirm_are_never_run_blocks(tmp_path):
    """A docstring or confirm fence with run after it is still only printed, never executed."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ```docstring run
        Printed.
        ```

        ```confirm run
        Confirmed.
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert [block.kind for block in parsed.steps[0].blocks] == ["docstring", "confirm"]


def test_parse_finds_blocks_inside_lists(tmp_path):
    """Fences nested in a list item are blocks, with the list indentation removed."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        1. Build it:

           ```sh run
           make build
           ```
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.steps[0].blocks == (runbook.Block(kind="run", language="sh", content="make build\n", line=5),)


def test_parse_treats_deeper_headings_as_prose(tmp_path):
    """### and deeper stay inside the current step."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ### Build

        ```sh run
        make build
        ```

        #### Publish

        ```sh run
        make publish
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert [step.name for step in parsed.steps] == ["Release"]
    assert [block.content for block in parsed.steps[0].blocks] == ["make build\n", "make publish\n"]


def test_parse_ignores_headings_inside_fences(tmp_path):
    """A ## line inside a fence is code, not a step."""
    path = write_runbook(
        tmp_path,
        """\
        ## Release

        ```sh run
        cat <<EOF
        ## Not a step
        EOF
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert [step.name for step in parsed.steps] == ["Release"]


def test_parse_treats_setext_h2_as_a_step(tmp_path):
    """An underlined heading renders as an h2, so it starts a step like ## does."""
    path = write_runbook(
        tmp_path,
        """\
        Release
        -------

        ```sh run
        make release
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert [step.name for step in parsed.steps] == ["Release"]
    assert len(parsed.steps[0].blocks) == 1


def test_parse_keeps_blocks_before_first_step_in_preamble(tmp_path):
    """Blocks before the first ## aren't in any step; validation reports them later."""
    path = write_runbook(
        tmp_path,
        """\
        # Releasing

        ```sh
        documentation, ignored
        ```

        ```sh run
        make release
        ```

        ## Release
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.preamble == (runbook.Block(kind="run", language="sh", content="make release\n", line=7),)
    assert parsed.steps == (runbook.Step(name="Release", line=11, blocks=()),)


def test_parse_counts_lines_from_top_of_file(tmp_path):
    """Step and block line numbers point at the file, frontmatter included."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        title: Release
        ---

        ## Release

        ```sh run
        make release
        ```
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.steps[0].line == 5
    assert parsed.steps[0].blocks[0].line == 7


def test_parse_does_not_mistake_frontmatter_for_a_heading(tmp_path):
    """The closing --- would underline the YAML as a heading if the body parser saw it."""
    path = write_runbook(tmp_path, "---\ntitle: Release\n---\n")

    parsed = runbook.parse(path)

    assert parsed.frontmatter == {"title": "Release"}
    assert parsed.steps == ()


def test_parse_reports_body_line_that_is_not_utf8(tmp_path):
    """Bytes that aren't UTF-8 in the body are an error naming the line in the file."""
    path = tmp_path / "runbook.md"
    path.write_bytes(b"---\ntitle: Release\n---\n\n## Step\n\xff\xfe\n")

    with pytest.raises(runbook.RunbookError, match="line 6 isn't valid UTF-8"):
        runbook.parse(path)


def test_parse_all_features_fixture_into_steps_and_blocks():
    """The fixture using every part of the format parses into the expected steps and blocks."""
    parsed = runbook.parse(RUNBOOKS / "all_features.md")

    assert parsed.preamble == ()
    assert parsed.steps == (
        runbook.Step(
            name="Check the version",
            line=24,
            blocks=(
                runbook.Block(kind="docstring", language=None, content="Releasing <VERSION>.\n", line=26),
                runbook.Block(kind="run", language="sh", content='echo "Releasing <VERSION>"\n', line=30),
            ),
        ),
        runbook.Step(
            name="Update the version",
            line=38,
            blocks=(
                runbook.Block(
                    kind="confirm",
                    language=None,
                    content='Set version = "<VERSION>" in pyproject.toml and save it.\n',
                    line=46,
                ),
                runbook.Block(kind="run", language="python", content='print("Version <VERSION> set")\n', line=50),
            ),
        ),
        runbook.Step(
            name="Build and publish",
            line=54,
            blocks=(
                runbook.Block(kind="run", language="bash", content='echo "Building <VERSION>"\n', line=58),
                runbook.Block(
                    kind="run",
                    language="shell",
                    content='echo "Publishing with a ${#PUBLISH_TOKEN} character token"\n',
                    line=64,
                ),
            ),
        ),
    )


def test_parse_all_features_fixture_core_keys():
    """Core frontmatter keys are read into the model."""
    parsed = runbook.parse(RUNBOOKS / "all_features.md")

    assert parsed.title == "Release example"
    assert parsed.description == "A runbook that uses every part of the format."
    assert parsed.output_path == "logs/release-<VERSION>.md"
    assert parsed.python == "python3"


def test_parse_all_features_fixture_inputs():
    """Declared inputs are read in order, with their optional pattern and secret flag."""
    parsed = runbook.parse(RUNBOOKS / "all_features.md")

    assert parsed.inputs == (
        Input(name="VERSION", description="The version being released, e.g. 1.2.0", pattern=r"^\d+\.\d+\.\d+$"),
        Input(name="PUBLISH_TOKEN", description="Token for the package index", secret=True),
    )


def test_parse_minimal_fixture():
    """The smallest valid runbook: a title, one step and one run block."""
    parsed = runbook.parse(RUNBOOKS / "minimal.md")

    assert parsed.title == "Minimal"
    assert parsed.inputs == ()
    assert parsed.steps == (
        runbook.Step(
            name="Say hello",
            line=5,
            blocks=(runbook.Block(kind="run", language="sh", content="echo hello\n", line=7),),
        ),
    )


def test_parse_without_frontmatter_has_no_core_keys(tmp_path):
    """Missing keys are None rather than errors; validation reports a missing title."""
    path = write_runbook(tmp_path, "## Step\n")

    parsed = runbook.parse(path)

    assert (parsed.title, parsed.description, parsed.output_path, parsed.python, parsed.css) == (None,) * 5
    assert parsed.step is False
    assert parsed.inputs == ()


@pytest.mark.parametrize(
    "value, step",
    [("true", True), ("false", False), ("always", True), ("0", False)],
    ids=["true", "false", "truthy, which check reports", "falsy, which check reports"],
)
def test_parse_reads_step(value, step, tmp_path):
    """step is read as true or false. Anything else steps if it's truthy, so it can only make a run ask more."""
    path = write_runbook(tmp_path, f"---\ntitle: T\nstep: {value}\n---\n")

    assert runbook.parse(path).step is step


def test_parse_core_key_that_is_not_a_string_is_none(tmp_path):
    """A core key with the wrong type is left for validation, but kept in the raw frontmatter."""
    path = write_runbook(tmp_path, "---\ntitle: [Release, it]\ncss: 3\n---\n")

    parsed = runbook.parse(path)

    assert (parsed.title, parsed.css) == (None, None)
    assert parsed.frontmatter["title"] == ["Release", "it"]
    assert parsed.frontmatter["css"] == 3


def test_parse_reads_css_as_written(tmp_path):
    """css is the stylesheet's path as the runbook gives it, relative to the runbook. check says if it's wrong."""
    path = write_runbook(tmp_path, "---\ntitle: T\ncss: styles/prod.css\n---\n")

    assert runbook.parse(path).css == "styles/prod.css"


def test_parse_skips_malformed_inputs(tmp_path):
    """Inputs without a string name and description are left out; validation reports them from the frontmatter."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        title: Release
        inputs:
          - VERSION
          - description: No name
          - name: NO_DESCRIPTION
          - name: 42
            description: Name isn't a string
          - name: GOOD
            description: Kept
        ---
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.inputs == (Input(name="GOOD", description="Kept"),)
    assert len(parsed.frontmatter["inputs"]) == 5


def test_parse_inputs_that_are_not_a_list_are_empty(tmp_path):
    """inputs has to be a list of mappings; anything else gives no inputs."""
    path = write_runbook(tmp_path, "---\ntitle: Release\ninputs: VERSION\n---\n")

    parsed = runbook.parse(path)

    assert parsed.inputs == ()


def test_parse_pattern_that_is_not_a_string_is_none(tmp_path):
    """A pattern with the wrong type is dropped rather than turned into a string."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: VERSION
            description: Version
            pattern: [1, 2]
        ---
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.inputs == (Input(name="VERSION", description="Version"),)


def test_parse_reads_an_inputs_default(tmp_path):
    """A string default is kept on the input."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: BRANCH
            description: The branch
            default: main
        ---
        """,
    )

    assert runbook.parse(path).inputs == (Input(name="BRANCH", description="The branch", default="main"),)


def test_parse_drops_a_default_that_is_not_a_string(tmp_path):
    """default: 1.10 is the number 1.1 to YAML, so it's dropped rather than turned into the wrong string."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: VERSION
            description: Version
            default: 1.10
        ---
        """,
    )

    assert runbook.parse(path).inputs == (Input(name="VERSION", description="Version"),)


def test_parse_never_gives_a_secret_a_default(tmp_path):
    """A secret's default would be its value written in the runbook, so it's never used, even without check."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: TOKEN
            description: Token
            secret: true
            default: s3cret
        ---
        """,
    )

    assert runbook.parse(path).inputs == (Input(name="TOKEN", description="Token", secret=True),)


def test_parse_reads_a_default_in_an_input_block(tmp_path):
    """An input block's default is read the same way as one in the frontmatter."""
    path = write_runbook(
        tmp_path,
        """\
        ## Open the pull request

        ```input
        name: BASE
        description: The branch to merge into
        default: main
        ```
        """,
    )

    [block] = runbook.parse(path).steps[0].blocks

    assert block.input == Input(name="BASE", description="The branch to merge into", default="main")


def test_parse_reads_an_inputs_choices(tmp_path):
    """A list of strings is kept as the input's choices, in order."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: FE_SET
            description: Which set
            choices: [comms, billing, all]
        ---
        """,
    )

    assert runbook.parse(path).inputs == (
        Input(name="FE_SET", description="Which set", choices=("comms", "billing", "all")),
    )


@pytest.mark.parametrize("choices", ["comms", "[]", "[comms, 3]", "{a: b}"])
def test_parse_drops_choices_that_are_not_a_list_of_strings(choices, tmp_path):
    """Choices of the wrong shape are dropped, so they can't accept or refuse the wrong values; check reports them."""
    path = write_runbook(
        tmp_path, f"---\ninputs:\n  - name: FE_SET\n    description: Which set\n    choices: {choices}\n---\n"
    )

    assert runbook.parse(path).inputs == (Input(name="FE_SET", description="Which set"),)


def test_parse_never_gives_a_secret_choices(tmp_path):
    """A secret's choices would list its possible values in the runbook, so they're never used."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: TOKEN
            description: Token
            secret: true
            choices: [one, two]
        ---
        """,
    )

    assert runbook.parse(path).inputs == (Input(name="TOKEN", description="Token", secret=True),)


def test_parse_reads_choices_in_an_input_block(tmp_path):
    """An input block's choices are read the same way as a frontmatter input's."""
    path = write_runbook(
        tmp_path,
        "## Deploy\n\n```input\nname: ENV\ndescription: Where to deploy\nchoices: [staging, prod]\n```\n",
    )

    [block] = runbook.parse(path).steps[0].blocks

    assert block.input == Input(name="ENV", description="Where to deploy", choices=("staging", "prod"))


def test_parse_secret_that_is_not_a_bool_is_still_secret(tmp_path):
    """Anything truthy marks an input secret, so a typo can only hide a value, never leak it."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        inputs:
          - name: TOKEN
            description: Token
            secret: "false"
        ---
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.inputs[0].secret is True


def test_parse_records_the_line_of_each_frontmatter_key_and_input(tmp_path):
    """Each top-level key and each input entry has the file line it starts on, so validation can point at it."""
    path = write_runbook(
        tmp_path,
        """\
        ---
        title: Release

        inputs:
          - name: VERSION
            description: The version
          - name: TOKEN
            secret: true
        extra: 1
        ---
        """,
    )

    parsed = runbook.parse(path)

    assert parsed.lines == {"title": 2, "inputs": 4, "inputs.0": 5, "inputs.1": 7, "extra": 9}


def test_parse_records_no_lines_without_frontmatter(tmp_path):
    """A runbook with no frontmatter has no frontmatter lines."""
    path = write_runbook(tmp_path, "## Step\n")

    assert runbook.parse(path).lines == {}


def test_parse_records_lines_of_inputs_that_are_not_mappings(tmp_path):
    """Every list item gets a line, even ones that aren't valid inputs, so validation can point at those too."""
    path = write_runbook(tmp_path, "---\ninputs:\n  - VERSION\n  - name: OK\n    description: ok\n---\n")

    assert runbook.parse(path).lines == {"inputs": 2, "inputs.0": 3, "inputs.1": 4}


def test_parse_input_block_into_an_input(tmp_path):
    """An input fence is an input block, holding the input its YAML declares."""
    path = write_runbook(
        tmp_path,
        """\
        ## Publish

        ```input
        name: OTP
        description: The code from your authenticator app
        pattern: '^\\d{6}$'
        secret: true
        ```
        """,
    )

    [block] = runbook.parse(path).steps[0].blocks

    assert block.kind == "input"
    assert block.line == 3
    assert block.input == Input(
        name="OTP", description="The code from your authenticator app", pattern=r"^\d{6}$", secret=True
    )


def test_parse_input_block_with_only_name_and_description(tmp_path):
    """pattern and secret are optional, as for frontmatter inputs."""
    path = write_runbook(tmp_path, "## Step\n\n```input\nname: PR\ndescription: The PR number\n```\n")

    [block] = runbook.parse(path).steps[0].blocks

    assert block.input == Input(name="PR", description="The PR number")


@pytest.mark.parametrize(
    "content",
    [
        "name: PR\n",  # no description
        "description: no name\n",
        "- name: PR\n  description: a list, not a mapping\n",
        "name: [unclosed\n",  # not valid YAML
        "",
    ],
)
def test_parse_keeps_input_blocks_that_are_not_valid_inputs_without_an_input(tmp_path, content):
    """A malformed input block is still an input block, so check can report it, but it declares nothing."""
    path = write_runbook(tmp_path, f"## Step\n\n```input\n{content}```\n")

    [block] = runbook.parse(path).steps[0].blocks

    assert block.kind == "input"
    assert block.input is None
    assert block.content == content


def test_parse_other_blocks_have_no_input(tmp_path):
    """Only input blocks carry an input."""
    path = write_runbook(tmp_path, "## Step\n\n```sh run\necho hi\n```\n")

    [block] = runbook.parse(path).steps[0].blocks

    assert block.input is None


def test_render_html_renders_the_body_but_not_the_frontmatter():
    """Only what comes after the closing --- is rendered."""
    html = runbook.render_html("---\ntitle: Release\n---\n\nShip *it*.\n")

    assert html == "<p>Ship <em>it</em>.</p>\n"


def test_render_html_wraps_a_run_block_with_its_kind_line_and_language():
    """A run block is an rd-block hook for the page, with the line parse gives it."""
    html = runbook.render_html("---\ntitle: Release\n---\n\n## Step\n\n```sh run\necho hi\n```\n")

    assert (
        '<div class="rd-block" data-kind="run" data-line="7" data-lang="sh"><pre><code>echo hi\n</code></pre></div>\n'
        in html
    )


@pytest.mark.parametrize("kind", ["docstring", "confirm", "input"])
def test_render_html_wraps_other_rundot_blocks_without_a_language(kind):
    """Docstring, confirm and input blocks are rd-blocks too, but only run blocks have a language."""
    html = runbook.render_html(f"## Step\n\n```{kind}\nname: PR\n```\n")

    assert f'<div class="rd-block" data-kind="{kind}" data-line="3"><pre><code>name: PR\n</code></pre></div>\n' in html


def test_render_html_escapes_code_and_language_inside_blocks():
    """Block code is shown as text, and a hostile language can't break out of its attribute."""
    html = runbook.render_html('## Step\n\n```a"&<b run\n</code><script>alert(1)</script> & done\n```\n')

    assert 'data-lang="a&quot;&amp;&lt;b"' in html
    assert "<pre><code>&lt;/code&gt;&lt;script&gt;alert(1)&lt;/script&gt; &amp; done\n</code></pre>" in html
    assert "<script>" not in html


def test_render_html_leaves_fences_that_are_not_rundot_blocks_as_plain_code():
    """Documentation fences render as markdown-it renders them, with no rd-block."""
    html = runbook.render_html('## Step\n\n```json\n{"a": 1}\n```\n\n```sh\necho hi\n```\n')

    assert "rd-block" not in html
    assert '<pre><code class="language-json">{&quot;a&quot;: 1}\n</code></pre>' in html
    assert '<pre><code class="language-sh">echo hi\n</code></pre>' in html


def test_render_html_numbers_step_headings_in_order():
    """Each h2 starts a step, numbered from 1, including setext ones; deeper headings and fenced ones don't."""
    html = runbook.render_html(
        "# Title\n\n## First\n\n### Detail\n\n```md\n## Not a step\n```\n\nSecond\n------\n\n## Third\n"
    )

    assert "<h1>Title</h1>" in html
    assert '<h2 data-step="1">First</h2>' in html
    assert "<h3>Detail</h3>" in html
    assert '<h2 data-step="2">Second</h2>' in html
    assert '<h2 data-step="3">Third</h2>' in html
    assert html.count("data-step") == 3


def test_render_html_renders_prose_lists_links_and_images():
    """Everything between blocks renders as markdown, so the page shows the documentation half."""
    html = runbook.render_html(
        'Read [the docs](https://rundot.dev) first.\n\n- one\n- two\n\n1. first\n\n![logo](logo.png "Logo")\n'
    )

    assert html == (
        '<p>Read <a href="https://rundot.dev">the docs</a> first.</p>\n'
        "<ul>\n<li>one</li>\n<li>two</li>\n</ul>\n"
        "<ol>\n<li>first</li>\n</ol>\n"
        '<p><img src="logo.png" alt="logo" title="Logo" /></p>\n'
    )


def test_render_html_renders_tables():
    """Tables are on, as on GitHub."""
    html = runbook.render_html("| Key | Value |\n|---|--:|\n| a | 1 |\n")

    assert html == (
        "<table>\n<thead>\n<tr>\n<th>Key</th>\n"
        '<th style="text-align:right">Value</th>\n</tr>\n</thead>\n'
        "<tbody>\n<tr>\n<td>a</td>\n"
        '<td style="text-align:right">1</td>\n</tr>\n</tbody>\n</table>\n'
    )


def test_render_html_passes_raw_html_through_for_the_sanitiser():
    """Raw HTML is kept as written here; rundot.web's sanitiser decides what survives."""
    html = runbook.render_html(
        "<details><summary>More</summary>\n\nHidden.\n\n</details>\n\n<script>alert(1)</script>\n"
    )

    assert "<details><summary>More</summary>\n" in html
    assert "<p>Hidden.</p>\n</details>\n" in html
    assert "<script>alert(1)</script>\n" in html


def test_render_html_counts_lines_from_the_top_without_frontmatter():
    """With no frontmatter, a fence on line 1 is data-line 1."""
    html = runbook.render_html("```sh run\necho hi\n```\n")

    assert 'data-line="1"' in html


def test_render_html_rejects_unclosed_frontmatter():
    """Frontmatter that never closes is the same error as for parse."""
    with pytest.raises(runbook.RunbookError, match="frontmatter has no closing ---"):
        runbook.render_html("---\ntitle: Release\n\n## Step\n")


# broken-body.md isn't valid UTF-8, so it can't be a str to render; parse reports it instead.
RENDERABLE = sorted(path for path in RUNBOOKS.rglob("*.md") if path.name != "broken-body.md")


@pytest.mark.parametrize("path", RENDERABLE, ids=lambda path: str(path.relative_to(RUNBOOKS)))
def test_render_html_hooks_match_parse_for_every_fixture(path):
    """Every block parse finds has an rd-block with the same kind, line and language, and every step a number."""
    parsed = runbook.parse(path)

    html = runbook.render_html(path.read_text(encoding="utf-8"))

    blocks = [*parsed.preamble, *(block for step in parsed.steps for block in step.blocks)]
    hooks = re.findall(r'<div class="rd-block" data-kind="(\w+)" data-line="(\d+)"(?: data-lang="([^"]*)")?>', html)
    assert hooks == [(block.kind, str(block.line), block.language or "") for block in blocks]
    assert re.findall(r'<h2 data-step="(\d+)">', html) == [str(n) for n in range(1, len(parsed.steps) + 1)]

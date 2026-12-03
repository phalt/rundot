"""Tests that the examples in the docs are real, valid runbooks, so the docs can't drift from the format."""

import inspect
import re
import shutil
import sys
import tomllib
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest
from click.testing import CliRunner
from markdown_it import MarkdownIt

from rundot import backends, cli
from rundot.backends import Backend, Problem, load_backends
from rundot.runbook import parse
from rundot.validate import CORE_KEYS, validate
from tests.output import overview, printed
from tests.test_jsonlines import EXAMPLES

ROOT = Path(__file__).parent.parent
DOCS = ROOT / "docs"

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")


@pytest.fixture
def runner(monkeypatch):
    """Fixture providing a Click CLI test runner, with plain output even if the environment forces colour."""
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    return CliRunner()


def fences(path: Path) -> list[tuple[str, str]]:
    """Each fenced code block in a markdown file, as its info string and its content."""
    tokens = MarkdownIt("commonmark").parse(path.read_text())
    return [(token.info, token.content) for token in tokens if token.type == "fence"]


def check_example(text: str, tmp_path: Path) -> list[str]:
    """Write a runbook from the docs to a file and return everything check finds in it."""
    path = tmp_path / "RELEASING.md"
    path.write_text(text)
    return [f"{finding.line}: {finding.message}" for finding in validate(parse(path), load_backends()).findings]


def test_the_home_page_example_runbook_is_valid(tmp_path, without_shellcheck):
    """The runbook on the home page passes check with no errors or warnings."""
    [example] = re.findall(r"^````markdown\n(.*?)^````$", (DOCS / "index.md").read_text(), re.MULTILINE | re.DOTALL)

    assert check_example(example, tmp_path) == []


def test_the_library_pages_worked_example_is_a_valid_book(tmp_path, without_shellcheck):
    """The library page's frontend rebuild passes check, and shows what the page says it does."""
    [example] = re.findall(r"^````markdown\n(.*?)^````$", (DOCS / "library.md").read_text(), re.MULTILINE | re.DOTALL)

    assert check_example(example, tmp_path) == []
    assert 'source "$NVM_DIR/nvm.sh"' in example
    assert "choices:" in example


def test_the_library_page_is_in_the_docs_nav():
    """The library page is listed in the site's navigation, under Documentation."""
    nav = (ROOT / "mkdocs.yml").read_text()

    assert "    - 📚 Your runbook library: library.md\n" in nav


def test_the_runbook_format_frontmatter_example_is_valid(tmp_path, without_shellcheck):
    """The frontmatter example uses every key, all valid, and its inputs only need using to make a clean runbook."""
    [frontmatter] = re.findall(
        r"^```yaml\n(---\n.*?---\n)```$", (DOCS / "runbook-format.md").read_text(), re.MULTILINE | re.DOTALL
    )
    body = '\n## Release\n\n```sh run\necho "<VERSION>" "$PUBLISH_TOKEN"\n```\n\n```python run\nprint("ok")\n```\n'
    # The stylesheet it names has to be next to the runbook.
    (tmp_path / re.findall(r"^css: (\S+)", frontmatter, re.MULTILINE)[0]).write_text("")

    findings = check_example(frontmatter + body, tmp_path)

    assert sorted(re.findall(r"^(\w+):", frontmatter, re.MULTILINE)) == sorted(CORE_KEYS)

    # The example sets python: uv run python, which is a real command wherever these tests run with uv.
    assert findings == []


def test_every_class_and_variable_the_styles_section_names_is_in_rundots_stylesheet():
    """So a runbook's stylesheet can't be pointed at a name rundot doesn't use, or no longer uses."""
    page = (DOCS / "runbook-format.md").read_text()
    section = page[page.index("### Your own styles") : page.index("### Diagrams")]
    stylesheet = (ROOT / "rundot" / "web" / "static" / "rundot.css").read_text()
    names = set(re.findall(r"`[^`]*`", section))
    classes = {name for code in names for name in re.findall(r"\.rd-[\w-]+", code)}
    variables = {name for code in names for name in re.findall(r"--[\w-]+", code)}

    assert len(classes) >= 10 and len(variables) >= 5
    assert sorted(name for name in classes if not re.search(rf"\{name}\b(?!-)", stylesheet)) == []
    assert sorted(name for name in variables if f"{name}:" not in stylesheet) == []


def test_the_changelog_in_the_docs_matches_the_one_at_the_root():
    """docs/CHANGELOG.md is a copy of CHANGELOG.md, so the site always shows the real change log."""
    root = Path(__file__).parent.parent

    assert (root / "docs" / "CHANGELOG.md").read_text() == (root / "CHANGELOG.md").read_text()


def test_the_readme_example_runs_as_written(runner, tmp_path, monkeypatch, without_shellcheck):
    """The README's check-then-run commands, on the README's runbook, pass the check and run every step."""
    blocks = fences(ROOT / "README.md")
    [runbook] = [content for info, content in blocks if info == "markdown"]
    (tmp_path / "hello.md").write_text(runbook)
    monkeypatch.chdir(tmp_path)
    [commands] = [content for info, content in blocks if info == "sh" and content.startswith("rundot ")]
    assert commands.splitlines() == ["rundot check hello.md", "rundot hello.md"]

    check, run = [runner.invoke(cli.cli, line.split()[1:], input="Paul\ny\n") for line in commands.splitlines()]

    assert check.exit_code == 0, check.output
    assert run.exit_code == 0, run.output
    assert "Hello, Paul!" in run.output
    assert "Paul has 4 letters" in run.output
    # A runbook runs in the folder you're in.
    assert "".join(overview(run.output)["directory"]) == str(tmp_path)


def test_the_backends_page_shows_the_real_backend_protocol():
    """Problem, the Backend protocol and stream() on the backends page are rundot's own, word for word."""
    code = [content for info, content in fences(DOCS / "backends.md") if info == "python"]

    assert any(inspect.getsource(Problem) in block for block in code)
    assert any(inspect.getsource(Backend) in block for block in code)
    stream_definition = inspect.getsource(backends.stream).splitlines()[0]
    assert any(stream_definition in block.splitlines() for block in code)


@pytest.fixture
def node_backend(tmp_path, monkeypatch):
    """The example backend from the backends page, installed the way its pyproject.toml registers it."""
    blocks = fences(DOCS / "backends.md")
    [pyproject] = [tomllib.loads(content) for info, content in blocks if info == "toml" and "[project]" in content]
    [(name, value)] = pyproject["project"]["entry-points"]["rundot.backends"].items()
    module, cls = value.split(":")
    [source] = [content for info, content in blocks if info == "python" and f"class {cls}:" in content]
    (tmp_path / f"{module}.py").write_text(source)
    monkeypatch.syspath_prepend(tmp_path)
    installed = list(backends.installed_entry_points())
    node = EntryPoint(name=name, value=value, group=backends.ENTRY_POINT_GROUP)
    monkeypatch.setattr(backends, "installed_entry_points", lambda: [*installed, node])
    yield
    sys.modules.pop(module, None)


@needs_node
def test_the_example_backend_runs_the_example_runbook(runner, node_backend, tmp_path):
    """The backends page's runbook runs its js block with the page's example backend."""
    [runbook] = [content for info, content in fences(DOCS / "backends.md") if info == "markdown"]
    path = tmp_path / "hello-node.md"
    path.write_text(runbook)

    result = runner.invoke(cli.cli, ["run", str(path)], input="y\n")

    assert result.exit_code == 0, result.output
    assert any(line.startswith("Hello from Node v") for line in printed(result.output)), result.output


@needs_node
def test_the_example_backend_finds_syntax_errors_on_the_right_line(runner, node_backend, tmp_path):
    """check reports a syntax error the example backend finds at its line in the runbook."""
    path = tmp_path / "runbook.md"
    path.write_text('---\ntitle: T\n---\n\n## Broken\n\n```js run\nconsole.log("ok");\nconst = 1;\n```\n')

    result = runner.invoke(cli.cli, ["check", str(path)])

    assert result.exit_code == 1
    assert f"{path}:9: error: SyntaxError: Unexpected token '='" in result.output.splitlines()


def test_the_input_block_examples_are_valid(tmp_path, without_shellcheck):
    """Each snippet in the format page's input blocks section passes check, inside the smallest runbook it needs."""
    page = (DOCS / "runbook-format.md").read_text()
    section = page[page.index("### Input blocks") : page.index("## Steps")]
    snippets = re.findall(r"^````markdown\n(.*?)^````$", section, re.MULTILINE | re.DOTALL)
    assert len(snippets) == 2

    for snippet in snippets:
        # Declare VERSION only for the snippet that uses it, so an unused input can't hide a real problem.
        inputs = "inputs:\n  - name: VERSION\n    description: The version\n" if "<VERSION>" in snippet else ""
        body = snippet if snippet.startswith("## ") else "## Publish\n\n" + snippet

        assert check_example(f"---\ntitle: T\n{inputs}---\n\n{body}", tmp_path) == [], snippet


def test_the_json_event_table_matches_what_json_prints():
    """Each event in the command line page's --json table, with exactly the fields --json prints for it."""
    page = (DOCS / "cli.md").read_text()
    section = page[page.index("### --json") :]
    rows = re.findall(r"^\| `([a-z_]+)` \| `\w+` \| (.*) \|$", section, re.MULTILINE)
    # Notes in brackets, such as (or `null`), aren't fields.
    documented = {event: set(re.findall(r"`(\w+)`", re.sub(r"\(.*?\)", "", fields))) for event, fields in rows}
    printed_fields = {expected["event"]: set(expected) - {"event", "at"} for _, expected in EXAMPLES}

    assert documented == printed_fields


def test_every_run_option_is_on_the_command_line_page():
    """So a new flag can't go undocumented."""
    page = (DOCS / "cli.md").read_text()
    options = [option for param in cli.run_runbook.params for option in [*param.opts, *param.secondary_opts]]

    assert [option for option in options if option.startswith("--") and f"`{option}`" not in page] == []


def nav_pages() -> list[str]:
    """Every page the site's navigation lists, as its path under docs/."""
    return re.findall(r"^\s+- .*: (\S+\.md)$", (ROOT / "mkdocs.yml").read_text(), re.MULTILINE)


def test_every_page_in_the_nav_exists():
    """So the nav can't point at a page that was moved or never written."""
    assert nav_pages()
    assert [page for page in nav_pages() if not (DOCS / page).is_file()] == []


def test_the_browser_page_is_in_the_docs_nav_next_to_the_command_line():
    """The rundot web page is listed under Documentation, straight after Command line."""
    nav = (ROOT / "mkdocs.yml").read_text()

    assert "    - 📟 Command line: cli.md\n    - 🌐 Run it in your browser: web.md\n" in nav


def images(path: Path) -> list[str]:
    """The target of every markdown image in a file, as written."""
    return re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", path.read_text())


@pytest.mark.parametrize("page", [ROOT / "README.md", *sorted(DOCS.glob("*.md"))], ids=lambda page: page.name)
def test_every_image_a_page_shows_exists(page):
    """A screenshot a page links to is in the repo, at the path the page uses."""
    local = [image for image in images(page) if "://" not in image]

    assert [image for image in local if not (page.parent / image).is_file()] == []


def test_the_browser_page_shows_screenshots():
    """docs/web.md shows the page, and the README and home page show the same screenshot of it."""
    assert len(images(DOCS / "web.md")) >= 10
    assert "docs/web.png" in images(ROOT / "README.md")
    assert "web.png" in images(DOCS / "index.md")


def test_every_screenshot_is_small():
    """Each screenshot is cropped and small, so the repo and the docs stay quick to fetch."""
    screenshots = [DOCS / "web.png", *(DOCS / "web").glob("*.png")]

    assert [path.name for path in screenshots if path.stat().st_size > 150_000] == []


def test_every_web_option_is_on_the_command_line_page():
    """So a new rundot web flag can't go undocumented."""
    page = (DOCS / "cli.md").read_text()
    options = [option for param in cli.web.params for option in [*param.opts, *param.secondary_opts]]

    assert "## rundot web" in page
    assert [option for option in options if option.startswith("--") and f"`{option}`" not in page] == []

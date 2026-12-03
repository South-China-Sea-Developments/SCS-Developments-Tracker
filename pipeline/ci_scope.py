"""Which tests a pull request needs (2026-12-03, the maintainer's choice: run only what a change touches).

The validate workflow asks this script, with the pull request's changed files, for one of four scopes:

  light     only data the maintainer decided, the docs or the top-level notes: the tests that read the
            data and a site build (about five minutes)
  site      only the site's templates, styles, scripts, link-preview cards and its own tests: the site
            tests (about forty minutes on a slow runner; most of the suite's time is the browser)
  pipeline  only pipeline modules the site does not import (and their tests): every test but the site's,
            and a site build (about fifteen minutes)
  full      anything else: the workflow, the build script, the reference or raw data, the shared test
            setup, a pipeline module the site imports, or a mix of site and pipeline

A push to main always runs the full suite, whatever the scope said. Which pipeline modules the site
imports is read from Python itself (importing web.build), so it stays true as the code changes.

Usage: python -m pipeline.ci_scope <base sha>   prints the changed files and the scope, and with
GITHUB_ENV set appends SCOPE=<scope> to it.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

DATA = re.compile(r"^(data/(events|moves|sources|corrections|claimants|episodes)\.csv|harvest/(airtable|audit|manual|presort)/|docs/(review|notes)/)")
DOCS = re.compile(r"^(docs/.+|[^/]+\.md|web/README\.md)$")
SITE = re.compile(r"^(web/templates/|web/static/|web/og/|tests/test_site\.py$|tests/vendor/)")
PIPELINE = re.compile(r"^(pipeline/\w+\.py|tests/test_\w+\.py)$")


def site_modules() -> set[str]:
    """The pipeline modules the site's build imports, directly or not. Asked of a fresh Python, since
    this one may have loaded other pipeline modules already (a test session, or this script itself)."""
    code = "import sys, web.build; print('\\n'.join(m for m in sys.modules if m == 'pipeline' or m.startswith('pipeline.')))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).stdout
    return set(out.split())


def scope(changed: list[str], imported_by_site: set[str]) -> str:
    changed = [f for f in changed if f]
    rest = [f for f in changed if not DATA.match(f) and not DOCS.match(f)]
    if not rest:
        return "light"
    if all(SITE.match(f) for f in rest):
        return "site"
    if all(PIPELINE.match(f) and f != "tests/test_site.py" for f in rest):
        modules = {f[:-3].replace("/", ".") for f in rest if f.startswith("pipeline/")}
        if not modules & imported_by_site:
            return "pipeline"
    return "full"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    base = argv[0]
    changed = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], capture_output=True, text=True, check=True).stdout.split("\n")
    print("\n".join(f for f in changed if f))
    s = scope(changed, site_modules())
    print(f"scope: {s}")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(f"SCOPE={s}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

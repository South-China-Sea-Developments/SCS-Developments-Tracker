"""Which tests a pull request needs: the four scopes, from the changed files."""
from pipeline.ci_scope import scope, site_modules

SITE_IMPORTS = {"pipeline", "pipeline.schema", "pipeline.gazetteer", "pipeline.release"}


def test_data_and_docs_alone_get_the_light_check():
    assert scope(["data/events.csv", "harvest/airtable/20261130T0718/decisions.json"], SITE_IMPORTS) == "light"
    assert scope(["docs/tickets/30-banner-fold-and-curtain.md", "README.md", "CONTEXT.md"], SITE_IMPORTS) == "light"


def test_the_site_alone_gets_the_site_tests():
    assert scope(["web/templates/home.html", "web/static/site.js", "web/static/style.css", "tests/test_site.py",
                  "docs/tickets/30-banner-fold-and-curtain.md"], SITE_IMPORTS) == "site"


def test_a_pipeline_module_the_site_does_not_import_gets_every_test_but_the_sites():
    assert scope(["pipeline/airtable.py", "tests/test_airtable.py"], SITE_IMPORTS) == "pipeline"
    assert scope(["tests/test_linkcheck.py"], SITE_IMPORTS) == "pipeline"


def test_everything_else_gets_the_full_suite():
    assert scope(["pipeline/schema.py"], SITE_IMPORTS) == "full"                      # the site imports it
    assert scope(["web/build.py"], SITE_IMPORTS) == "full"
    assert scope(["web/static/site.js", "pipeline/airtable.py"], SITE_IMPORTS) == "full"   # both sides
    assert scope([".github/workflows/validate.yml"], SITE_IMPORTS) == "full"
    assert scope(["tests/conftest.py"], SITE_IMPORTS) == "full"
    assert scope(["data/reference/gazetteer_extra.csv"], SITE_IMPORTS) == "full"
    assert scope(["pyproject.toml"], SITE_IMPORTS) == "full"


def test_the_sites_imports_are_read_from_python():
    import pipeline.airtable, pipeline.ci_scope  # noqa: F401  loaded here, yet not the site's (CI, 2026-12-03)
    mods = site_modules()
    assert "pipeline.ci_scope" not in mods
    assert "pipeline.schema" in mods and "pipeline.airtable" not in mods

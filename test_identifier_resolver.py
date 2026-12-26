"""Offline regression tests for identifier dispatch and request construction."""

from unittest.mock import patch

import pytest

from identifier_resolver import resolve_identifier


@pytest.mark.parametrize(
    "value,db,field,expected",
    [
        ("PMC5334499", "pmc", "pmcid", "PMC5334499"),
        ("PMCID: PMC5334499", "pmc", "pmcid", "PMC5334499"),
        ("pmid:5334499", "pubmed", "pmid", "5334499"),
    ],
)
def test_ncbi_namespace(value, db, field, expected):
    with patch("identifier_resolver.requests.get") as get:
        get.return_value.json.return_value = {
            "result": {"5334499": {"title": "Article"}}
        }
        record = resolve_identifier(value, timeout=4)
        assert get.call_args.kwargs["params"] == {
            "db": db,
            "id": "5334499",
            "retmode": "json",
        }
        assert get.call_args.kwargs["timeout"] == 4
        assert record[field] == expected
        assert record["url"].endswith("/" + expected + "/")
        assert ("pmid" in record) == (db == "pubmed")


def test_ncbi_error_is_not_an_empty_citation():
    with patch("identifier_resolver.requests.get") as get:
        get.return_value.json.return_value = {
            "result": {"12": {"error": "Invalid uid"}}
        }
        with pytest.raises(ValueError, match="not found"):
            resolve_identifier("PMC12")


@pytest.mark.parametrize("bad", ["PMC12-34", "pmid:12 34", "doi:xxx"])
def test_malformed_input_never_queries_a_different_id(bad):
    with patch("identifier_resolver.requests.get") as get:
        with pytest.raises(ValueError):
            resolve_identifier(bad)
        get.assert_not_called()


def test_doi_path_and_csl_fallbacks():
    with patch("identifier_resolver.requests.get") as get:
        get.return_value.json.return_value = {
            "issued": {"date-parts": [[]]},
            "published": {"date-parts": [[2019]]},
            "author": [{"literal": "Library Consortium"}],
        }
        record = resolve_identifier("(see 10.1234/abc(12)<X>#?;2-A).")
        assert (
            get.call_args.args[0]
            == "https://doi.org/10.1234/abc%2812%29%3CX%3E%23%3F%3B2-A"
        )
        assert record["doi"] == "10.1234/abc(12)<X>#?;2-A"
        assert record["year"] == "2019"
        assert record["authors"] == ["Library Consortium"]

import pytest

from ecotracker.conservation import IUCNRegistry
from ecotracker.iucn import normalize_status


def test_exact_scientific_match(registry):
    info = registry.lookup("Ailurus fulgens")
    assert (info.status_code, info.match_type, info.population) == ("EN", "exact", 10000)


def test_common_name_match_is_case_insensitive(registry):
    assert registry.lookup(None, "RED PANDA").matched_scientific_name == "Ailurus fulgens"


def test_subspecies_resolves_to_species(registry):
    info = registry.lookup("Panthera tigris tigris")
    assert info.match_type == "binomial"
    assert info.matched_common_name == "Tiger"


def test_fuzzy_match_tolerates_typos(registry):
    info = registry.lookup("Ailurus fulgen")
    assert info.match_type == "fuzzy"
    assert info.matched_common_name == "Red Panda"


def test_fuzzy_never_switches_species_in_same_genus(registry):
    # American flamingo is not in the dataset and must not become the Greater flamingo.
    assert registry.lookup("Phoenicopterus ruber").match_type == "none"


def test_ai_estimate_used_when_species_missing(registry):
    info = registry.lookup("Imaginarius fakeus", "Fake Beast", estimated_status="Vulnerable")
    assert (info.match_type, info.status_code, info.is_official) == ("ai_estimate", "VU", False)


def test_unknown_species_returns_not_evaluated(registry):
    info = registry.lookup("Unknown", "Unknown")
    assert (info.match_type, info.status_code) == ("none", "NE")


def test_unknown_population_is_none(registry):
    assert registry.lookup("Larus argentatus").population is None


def test_search_filters(registry):
    eagles = registry.search("eagle")
    assert len(eagles) > 3
    critical = registry.search(status_codes=["CR"])
    assert set(critical["Status_Code"]) == {"CR"}
    birds = registry.search(classes=["Aves"])
    assert set(birds["Taxonomic_Class"]) == {"Aves"}


def test_missing_csv_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        IUCNRegistry(tmp_path / "missing.csv")


def test_missing_columns_raise(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("Name,Status\nX,LC\n")
    with pytest.raises(ValueError, match="missing columns"):
        IUCNRegistry(path)


@pytest.mark.parametrize("text,code", [
    ("Critically Endangered", "CR"), ("EN", "EN"), ("vulnerable", "VU"),
    ("Least concern (stable)", "LC"), ("", "NE"), ("nonsense", "NE"),
])
def test_normalize_status(text, code):
    assert normalize_status(text).code == code

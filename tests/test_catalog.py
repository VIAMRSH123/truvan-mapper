"""The shipped catalogs must match the numbers the README states."""
from mapper import catalog
from mapper.catalog import SOURCE, TARGETS
from mapper.cli import DEFAULT_CONTROLS

REQUIRED_KEYS = ("id", "title", "summary", "keywords")


def _all_frameworks():
    return {SOURCE: catalog.iso_controls(), **{fw: catalog.target_items(fw) for fw in TARGETS}}


def test_catalog_sizes_match_readme():
    assert len(catalog.iso_controls()) == 38
    assert len(catalog.target_items("EU_AI_ACT")) == 16
    assert len(catalog.target_items("NIST_AI_RMF")) == 19


def test_ids_are_unique_within_each_framework():
    for fw, items in _all_frameworks().items():
        ids = [i["id"] for i in items]
        assert len(ids) == len(set(ids)), f"duplicate id in {fw}"


def test_every_item_has_required_fields():
    for fw, items in _all_frameworks().items():
        for item in items:
            for key in REQUIRED_KEYS:
                assert item.get(key), f"{fw} {item.get('id')} is missing {key!r}"
            assert isinstance(item["keywords"], list)


def test_default_controls_exist_in_iso_catalog():
    ids = {i["id"] for i in catalog.iso_controls()}
    assert set(DEFAULT_CONTROLS) <= ids

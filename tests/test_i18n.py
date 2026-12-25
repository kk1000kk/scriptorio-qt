import ast
import json
from pathlib import Path

import pytest

from scriptoria_qt import i18n

PACKAGE = Path(i18n.__file__).parent


def source_texts() -> set[str]:
    """Each literal text that the source gives to tr()."""
    texts = set()
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr":
                assert isinstance(node.args[0], ast.Constant), f"{path.name}:{node.lineno}: tr() needs a literal"
                texts.add(node.args[0].value)
    return texts


@pytest.mark.parametrize("catalog", sorted(PACKAGE.glob("locales/*.json")), ids=lambda p: p.stem)
def test_catalog_is_complete(catalog):
    translations = json.loads(catalog.read_text(encoding="utf-8"))
    texts = source_texts()
    assert texts - set(translations) == set(), "texts with no translation"
    assert set(translations) - texts == set(), "translations that the source does not use"
    for text, translation in translations.items():
        placeholders = lambda s: sorted(part.split("}")[0] for part in s.split("{")[1:])
        assert placeholders(text) == placeholders(translation), text


def test_set_language():
    try:
        assert i18n.set_language("fr_FR") == "fr"
        assert i18n.tr("&Save") == "&Enregistrer"
        assert i18n.set_language("xx") == "en"
        assert i18n.tr("&Save") == "&Save"
    finally:
        i18n.set_language("en")

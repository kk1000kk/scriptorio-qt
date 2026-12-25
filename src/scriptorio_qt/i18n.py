"""Translation of the interface text.

A catalog is a JSON file in `locales/`: English text to translated text.
To add a language, add `locales/<code>.json`. English needs no file.
"""

import json
from importlib.resources import files

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

_catalog: dict[str, str] = {}
_qt_translator = QTranslator()  # must stay alive while the application runs


def available_languages() -> list[str]:
    """Language codes, English first."""
    codes = [entry.name[:-5] for entry in files(__package__).joinpath("locales").iterdir() if entry.name.endswith(".json")]
    return ["en"] + sorted(codes)


def set_language(code: str | None, app=None) -> str:
    """Load the catalog of a language. With no code, use the language of the system. Return the code in use."""
    global _catalog
    code = (code or QLocale.system().name())[:2].lower()
    if code not in available_languages():
        code = "en"
    _catalog = {}
    if code != "en":
        _catalog = json.loads(files(__package__).joinpath("locales", f"{code}.json").read_text(encoding="utf-8"))
    if app is not None:
        # The standard dialogs of Qt (file dialog, Save/Discard/Cancel) have their own catalogs.
        app.removeTranslator(_qt_translator)
        path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if code != "en" and _qt_translator.load(f"qtbase_{code}", path):
            app.installTranslator(_qt_translator)
    return code


def tr(text: str) -> str:
    """The text in the current language, or the English text if the catalog does not have it."""
    return _catalog.get(text, text)

"""Make the screenshots of the web site, into docs/assets. Self-contained.

Run from the repository root, inside the dev shell:

    uv run python scripts/make_screenshots.py

The script downloads five real register scans from Wikimedia Commons into a
temporary cache, builds one demo archive for each language, and grabs the
window offscreen. Each transcript holds only the text that the page really
shows. Sources and licenses: see the sources section of docs/index.html and
docs/fr/index.html.
"""

import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from scriptorio_qt.i18n import set_language
from scriptorio_qt.main_window import MainWindow
from scriptorio_qt.tags import set_image_tags

OUT = Path(__file__).resolve().parent.parent / "docs" / "assets"
TEMP = Path(tempfile.gettempdir())
SCANS = TEMP / "scriptorio-qt-commons-scans"
USER_AGENT = "scriptorio-qt-docs (https://github.com/kk1000kk/scriptorio-qt)"

# Local name -> source file on Wikimedia Commons.
SOURCES = {
    "ninham-1796.jpg": "https://upload.wikimedia.org/wikipedia/commons/e/e1/Henry_Ninham_1796_baptism.jpg",
    "shakespeare-1564.jpg": "https://upload.wikimedia.org/wikipedia/commons/9/9e/Shakespeare_baptismal_record.jpg",
    "harting-1643.png": "https://upload.wikimedia.org/wikipedia/commons/f/f4/Harting_Parish_Register_extract_-_3_soldiers_buried_24_November_1643.png",
    "louis-charles-1785.jpg": "https://upload.wikimedia.org/wikipedia/commons/6/6c/Acte_de_bapt%C3%AAme_de_Louis_Charles.jpg",
    "saint-gervais-1865.jpg": "https://upload.wikimedia.org/wikipedia/commons/3/3c/Registre_des_bapt%C3%AAmes_%C3%A9glise_Saint-Gervais_de_Paris.JPG",
}

# directory -> (scan, tags, transcript)
DEMO = {
    "en": {
        "root": "parish-registers",
        "open": "norwich-1796/baptisms-p56-57.jpg",
        "query": "baptized",
        "filter": "baptism",
        "pages": {
            "norwich-1796/baptisms-p56-57.jpg": (
                "ninham-1796.jpg",
                ["baptism", "1796", "Norwich"],
                "# Baptisms 1796 — page 57 (partial)\n\n"
                "63. John Son of George Bambridge or Benbridge and Elizabeth\n"
                "his Wife late Burroughs Spinster was born the 12th Oct 1796\n"
                "& baptized privately 16 Oct 1796\n\n"
                "64. Charlotte Daughter of John Nutt and Grace his Wife late\n"
                "Hague Spinster was born the 14th Oct 1796 & baptized\n"
                "privately 23 Oct 1796\n\n"
                "65. Henry Son of John Ninham and Elizabeth his Wife late\n"
                "Vine Spinster was born the 15 Oct 1796 & baptized privately\n"
                "23 Oct 1796\n\n"
                "66. Harriet Daughter of George Jones & Ann his Wife late\n"
                "French Spinster was born 3d Nov 1796 & baptized privately\n"
                "6 Nov 1796\n",
            ),
            "stratford-1564/baptisms-april.jpg": (
                "shakespeare-1564.jpg",
                ["baptism", "1564", "Stratford"],
                "# Baptisms, April 1564\n\n"
                "26. Gulielmus filius Johannes Shakspere\n\n"
                "*The christening entry of William Shakespeare,\n"
                "Holy Trinity, Stratford-upon-Avon.*\n",
            ),
            "harting-1643/burials-november.png": (
                "harting-1643.png",
                ["burial", "1643", "Harting"],
                "# Burials and baptisms, November–December 1643 (partial)\n\n"
                "Henry Pitt was buryed Novemb the 18th. 1643\n\n"
                "Nicholas the sonne of John & Elizabeth Pescod was baptized\n"
                "Novemb the 19th. 1643\n\n"
                "There were three Souldiers buryed Novemb 24 1643\n\n"
                "Edward the sonne of Nicholas & [...] was baptized\n"
                "Novemb the 26. 1643\n\n"
                "Dorothy Miller Widdow was buryed Decemb 4. 1643\n\n"
                "[...]\n",
            ),
        },
    },
    "fr": {
        "root": "registres",
        "open": "versailles-1785/bapteme-louis-charles.jpg",
        "query": "baptisé",
        "filter": "baptême",
        "pages": {
            "versailles-1785/bapteme-louis-charles.jpg": (
                "louis-charles-1785.jpg",
                ["baptême", "1785", "Versailles"],
                "# Baptême de Louis Charles de France — 27 mars 1785\n\n"
                "L'an mil sept cent quatre vingt cinq, le vingt sept mars,\n"
                "**Louis Charles de France**, né de ce jour, fils de très\n"
                "haut, très puissant et très excellent Prince Louis Auguste,\n"
                "Roi de France et de Navarre, et de très haute, très\n"
                "puissante et très excellente Princesse Marie Antoinette\n"
                "Josèphe Jeanne, Archiduchesse d'Autriche, Reine de France\n"
                "et de Navarre, son épouse, a été baptisé dans la chapelle\n"
                "du Roi par Mgr le Prince Louis René Édouard, cardinal de\n"
                "la Sainte Église romaine, évêque et prince de Strasbourg\n"
                "[...]\n\n"
                "Le parrain a été très haut et très puissant Prince Louis\n"
                "Stanislas Xavier de France, Monsieur, frère du Roi, et la\n"
                "marraine très haute, très puissante et très excellente\n"
                "Princesse Marie Charlotte Louise de Lorraine, Archiduchesse\n"
                "d'Autriche, Reine des Deux-Siciles, sœur de la Reine [...]\n",
            ),
            "paris-1865/registre-titre.jpg": (
                "saint-gervais-1865.jpg",
                ["baptême", "1865", "Paris"],
                "# Registre des actes de baptême — 1865\n\n"
                "Diocèse de Paris. Paroisse St Gervais.\n\n"
                "Le présent Registre, contenant quatre-vingt-douze feuillets,\n"
                "a été revêtu de l'estampille de l'Archevêché, pour servir à\n"
                "l'enregistrement des Baptêmes de la Paroisse St Gervais.\n",
            ),
        },
    },
}


def fetch_scans() -> None:
    """Download each scan that the cache does not have."""
    SCANS.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        target = SCANS / name
        if target.exists():
            continue
        print("downloading", url)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        target.write_bytes(data)


def build_demo(language: str) -> Path:
    base = TEMP / f"scriptorio-qt-demo-{language}"
    if base.exists():
        shutil.rmtree(base)
    root = base / DEMO[language]["root"]
    for relative, (scan, tags, transcript) in DEMO[language]["pages"].items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SCANS / scan, target)
        target.with_suffix(".md").write_text(transcript, encoding="utf-8")
        set_image_tags(target, tags)
    return root


def shot(window, language: str, name: str) -> None:
    window.wait_idle()
    QApplication.processEvents()
    pixmap = window.grab()
    target = OUT / language / name
    assert pixmap.save(str(target))
    print("saved", target)


def run(language: str) -> None:
    (OUT / language).mkdir(parents=True, exist_ok=True)
    set_language(language)
    root = build_demo(language)
    settings_path = TEMP / f"scriptorio-qt-shots-{language}.ini"
    settings_path.unlink(missing_ok=True)
    cache = TEMP / f"scriptorio-qt-shots-cache-{language}"
    shutil.rmtree(cache, ignore_errors=True)
    settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
    window = MainWindow(settings, cache)
    window.resize(1360, 850)
    window.show()
    window.open_path(root)
    window.wait_idle()
    window.open_path(root / DEMO[language]["open"])
    for relative in DEMO[language]["pages"]:
        window.tree.expand(window.model.index(str(root / Path(relative).parent)))
    shot(window, language, "main.png")

    window.search_edit.setText(DEMO[language]["query"])
    window.search()
    shot(window, language, "search.png")

    window.search_edit.clear()
    window.set_filter_tags([DEMO[language]["filter"]])
    shot(window, language, "tags.png")
    window.set_filter_tags([])

    window.editor.document().setModified(False)
    window.close()


def main() -> int:
    fetch_scans()
    app = QApplication(sys.argv)
    # The offscreen platform theme names no icon paths: set them by hand.
    data = QStandardPaths.standardLocations(QStandardPaths.StandardLocation.GenericDataLocation)
    QIcon.setThemeSearchPaths([f"{directory}/icons" for directory in data])
    QIcon.setThemeName("breeze")
    for language in ("en", "fr"):
        run(language)
    return 0


if __name__ == "__main__":
    sys.exit(main())

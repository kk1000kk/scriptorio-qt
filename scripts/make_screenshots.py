"""Build two demo archives from real Wikimedia Commons scans, then save screenshots.

The scans are real register pages (sources and licenses: see the web pages).
Each transcript holds only the text that the page really shows.
"""

import os
import shutil
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from scriptorio_qt.i18n import set_language
from scriptorio_qt.main_window import MainWindow
from scriptorio_qt.tags import set_image_tags

OUT = Path("/tmp/sq-pages/assets")
SCANS = Path("/tmp/sq-commons-dl")

# directory -> (image file in SCANS, demo name, tags, transcript)
DEMO = {
    "en": {
        "root": "parish-registers",
        "open": "norwich-1796/baptisms-p56-57.jpg",
        "query": "baptized",
        "filter": "baptism",
        "pages": {
            "norwich-1796/baptisms-p56-57.jpg": (
                "Henry_Ninham_1796_baptism.jpg",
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
                "Shakespeare_baptismal_record.jpg",
                ["baptism", "1564", "Stratford"],
                "# Baptisms, April 1564\n\n"
                "26. Gulielmus filius Johannes Shakspere\n\n"
                "*The christening entry of William Shakespeare,\n"
                "Holy Trinity, Stratford-upon-Avon.*\n",
            ),
            "harting-1643/burials-november.png": (
                "Harting_Parish_Register_extract_-_3_soldiers_buried_24_November_1643.png",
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
                "Acte_de_bapt%C3%AAme_de_Louis_Charles.jpg",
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
                "Registre_des_bapt%C3%AAmes_%C3%A9glise_Saint-Gervais_de_Paris.JPG",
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


def build_demo(language: str) -> Path:
    base = Path(f"/tmp/sq-demo-{language}")
    if base.exists():
        shutil.rmtree(base)
    root = base / DEMO[language]["root"]
    for relative, (source, tags, transcript) in DEMO[language]["pages"].items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SCANS / source, target)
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
    settings_path = Path(f"/tmp/sq-pages/settings-{language}.ini")
    settings_path.unlink(missing_ok=True)
    shutil.rmtree(f"/tmp/sq-pages/cache-{language}", ignore_errors=True)
    settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
    window = MainWindow(settings, Path(f"/tmp/sq-pages/cache-{language}"))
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

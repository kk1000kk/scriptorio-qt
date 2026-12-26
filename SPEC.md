# scriptorio-qt specification

scriptorio-qt is a Python and Qt port of Scriptoria, a Pascal program by João Marcelo S. Vaz (GPLv3, 2010 to 2013).
The Pascal source is in `scriptoria-code/` for reference only.
`GLOSSARY.md` defines the terms.

## Decisions

| Subject           | Decision                                                                                               |
|-------------------|--------------------------------------------------------------------------------------------------------|
| Language          | Python 3.12 or later                                                                                   |
| Qt binding        | PySide6                                                                                                |
| Install           | `uv tool install .` gives the `scriptorio-qt` command. `uv run scriptorio-qt` runs it from the source. |
| License           | GPLv3, with a credit to Scriptoria                                                                     |
| Name              | `scriptorio-qt`, temporary                                                                             |
| Project file      | None. The working directory is the document.                                                           |
| Transcript format | Markdown, UTF-8, one file for each image                                                               |

## Window

1. The window has a splitter with the image view on one side and the editor on the other side.
2. The Options menu puts the image at the top, left, bottom or right.
3. An explorer panel shows the root directory. Refer to Navigation.
4. The application keeps the image position, the font and the window size between sessions (`QSettings`).

## Image

1. File > Open shows a file dialog for one image. Its directory becomes the working directory.
2. The application accepts an image path or a directory path as a command argument.
3. The supported formats are those that Qt reads: PNG, JPEG, TIFF, BMP, GIF, WebP.
4. Zoom In and Zoom Out are menu commands and toolbar buttons.
5. Ctrl + mouse wheel changes the zoom around the pointer.
6. A drag with the left mouse button moves the image.
7. Fit to Window and Actual Size are new commands.
8. Rotate Left (Ctrl+Shift+R) and Rotate Right (Ctrl+R) turn the view of the image by 90 degrees, then fit it to the window.
9. The rotation belongs to one image. The application never writes to the image file.
10. Each directory stores the rotation of its images in one `rotations.json` file: `{"image1.png": 90}`. The value is 90, 180 or 270 degrees clockwise.
11. The application writes each rotation change immediately. A directory with no rotation has no `rotations.json` file.
12. When an image opens, it shows with its stored rotation. An image with no stored rotation shows as the file is.

## Adjustments

1. The Brightness/Contrast dialog has two sliders, each from -255 to 255, and a Reset button.
2. The Color Balance dialog has Red, Green and Blue sliders, each from -255 to 255, and a Reset button.
3. The view shows the result while the slider moves.
4. The formulas are those of `scriptoria-code/src/Utils.pas`:
   - brightness: `v + b`
   - contrast: `((v/255 - 0.5) * ((255 + c)/255)^2 + 0.5) * 255`
   - color balance: `v + r`, `v + g`, `v + b` for each channel
   - each result is clamped to 0..255.
5. The adjustments stay active when the image changes, until a reset.
6. The application never writes to an image file.

## Transcript

1. When an image opens, the application loads its transcript into the editor.
2. If no transcript file exists, the editor is empty. The application makes no file before the first save.
3. Save (Ctrl+S) writes the transcript path. No file dialog shows.
4. A save of an empty editor with no transcript file writes nothing.
5. If unsaved changes exist when the image changes or the application closes, a prompt shows: Save, Discard, Cancel. Cancel keeps the current image.
6. The window title shows the image name and a mark for unsaved changes.
7. Two images with the same basename (`a.png`, `a.jpg`) share one transcript. This is a known limit.

## Editor

1. The editor shows the Markdown source as plain text with syntax colors. No rendered preview.
2. Commands: Undo, Redo, Cut, Copy, Paste, Delete, Select All.
3. Commands: Find, Find Next, Find Previous, Replace, Replace All. Options: match case, whole words.
4. Change Font shows a font dialog.
5. A command is disabled when it cannot run (for example, Find with empty text).

## Navigation

1. The side panel is an explorer: a tree of the root directory with its subdirectories and their images.
2. File > Open Folder, or a directory path as the command argument, sets the root directory. The last image that was open below this root directory opens. If none exists, the first image of the root directory opens.
3. If an image opens from outside the root directory, its directory becomes the root directory.
4. With no command argument, the application starts with the root directory of the last session and its last image.
5. A click on an image in the explorer opens it.
6. The explorer marks each image that has a transcript.
7. Previous Image and Next Image are menu commands, toolbar buttons and keyboard shortcuts (Alt+Left, Alt+Right). They move through the working directory only.
8. The order is a natural sort of the file names: `image2` is before `image10`.
9. Each change of image follows the unsaved-changes rule of the Transcript section.

## Search

1. A search field is above the explorer. Text > Search Transcripts (Ctrl+Shift+F) puts the cursor in it.
2. While the field has text, a result list replaces the explorer. An empty field with no checked tag shows the explorer again.
3. The search reads each transcript below the root directory. It reads the files, not the unsaved text of the editor.
4. A line is a match if it contains the text of the field. Upper case, lower case and accents make no difference.
5. The result list shows the path of each image one time, as a bold row. Below it, each match shows the part of the line around it.
6. A click on a result opens the image and selects the match in the editor.
7. The status bar shows the number of lines and transcripts with a match.

## Tags

1. An image has zero or more tags. The user makes the tags.
2. Each directory stores the tags of its images in one `tags.json` file: `{"image1.png": ["notaire", "1755"]}`.
3. A directory with no tags has no `tags.json` file.
4. A tag bar above the editor shows the tags of the open image. A click on a tag removes it.
5. The field of the tag bar adds a tag. It proposes the available tags: all the tags in use below the root directory.
6. If the new text and an available tag differ only in case or accents, the application uses the available tag.
7. The application writes each tag change immediately. Tags have no save prompt and no undo.
8. The Tags button beside the search field shows the available tags with check boxes.
9. While tags are checked, the result list shows only the images that have all the checked tags.
10. The tag filter and the text search work together: a result must agree with the two.

## Languages

1. The interface is in English or French.
2. The default is the language of the system. English shows if the system language has no catalog.
3. Options > Language selects System language, English or Français. The change applies at the next start.
4. A catalog is a JSON file, `src/scriptorio_qt/locales/<code>.json`: English text to translated text.
5. To add a language, add one catalog file. A test makes sure that each catalog is complete.
6. The standard dialogs of Qt (file dialog, Save/Discard/Cancel) use the catalogs of Qt.

## RTF conversion

1. File > Convert RTF Transcripts, also a toolbar button, makes a Markdown transcript for each RTF file below the root directory.
2. The transcript gets the text only. A blank line divides the paragraphs.
3. An RTF file that has a `.md` file beside it is ignored. No existing file changes, and the RTF files stay.
4. An RTF file with no text gives no transcript.
5. The command asks about unsaved changes first, then shows the number of files and asks for confirmation.
6. At the end, a message shows the number of transcripts and the files that failed.
7. The work runs in a thread. A progress dialog shows the number of files found, then the number of files converted.
8. The Cancel button of the progress dialog stops the work. The transcripts already made stay, and the next run continues with the other files.
9. The scan reads each directory one time, and the conversion reads and writes each file one time. This keeps the work short on a slow disk.
10. A fast reader handles the simple RTF files of a RichEdit control (WordPad). The `striprtf` package reads all other RTF files. A test makes sure that the two give the same text.

## Large root directories

The application must stay usable with more than 100 000 files on a slow disk.

1. A thread reads all the `tags.json` files one time when the root directory opens. Then the application keeps the available tags in memory.
2. The tag bar is usable before this thread completes. It then proposes only the tags known at that time.
3. A tag change that a different program makes shows only after the root directory opens again.
4. The search uses an index: the text of all the transcripts below the root directory, in memory. A search reads no file.
5. A thread fills the index when the root directory opens. It reads each directory list one time. It reads a transcript only if the file is new, or if its size or its change time is different.
6. The status bar shows the number of transcripts read. A search during this time gives the results known at that time, then runs again at the end.
7. The index is also a database file in the cache directory of the user, one file for each root directory. The next session reads the text from this file, not from the transcripts.
8. When the application saves a transcript, it updates the index immediately. After an RTF conversion, the thread reads the changes.
9. A change that a different program makes shows in the search after the root directory opens again.
10. The memory for the text has a limit of 300 million characters. Above the limit, the search reads the files of the transcripts that are not in memory.
11. The open of an image reads its directory list, its transcript and one `tags.json` file. It does not read the directory tree.

## Help

1. About shows the version, the license and the credit to Scriptoria.
2. Check for Updates asks GitHub for the latest release. Refer to Updates.

## Updates

1. The application contacts GitHub only when the user selects Help > Check for Updates. It makes no check at start.
2. If the latest release is newer, a dialog shows the two versions and the release notes.
3. The Windows installer and the AppImage can update themselves, with the "Update now" button.
4. The application downloads the file with a progress dialog and a Cancel button.
5. It compares the SHA-256 value of the file with the value that GitHub gives. It refuses a file with a wrong value or with no value.
6. It shows the save prompt for unsaved changes, starts the new version, and closes.
7. On Windows, the new version is the installer, which replaces the old version.
8. The AppImage replaces its own file. The path and the name of the file do not change.
9. The other install types (`.deb`, `.tar.gz`, uv) get a button that opens the release page, and the command to run.
10. An AppImage in a directory without write permission is one of these other types.

## Module layout

```
pyproject.toml
src/scriptorio_qt/
  __main__.py      entry point
  main_window.py   window, menus, actions, settings
  image_view.py    QGraphicsView: zoom, pan
  adjustments.py   lookup tables and dialogs, no Qt widgets in the math
  editor.py        QPlainTextEdit, Markdown colors, find and replace
  workdir.py       image list, natural sort, transcript path, search, no Qt
  tags.py          tags.json files, no Qt
  rotations.py     rotations.json files, no Qt
  tag_bar.py       tags of the open image
  convert.py       RTF to Markdown, no Qt
  update.py        latest release, download, self-update, no Qt
  updater.py       dialogs of Check for Updates
  i18n.py          tr() and the language selection
  locales/fr.json  French catalog
tests/
  test_adjustments.py
  test_workdir.py
```

`workdir.py` and the math of `adjustments.py` have no Qt imports, so the tests run without a display.

## Not in version 1

- Rendered Markdown preview
- Automatic save
- Automatic transcription (OCR, HTR)
- Print

# scriptorio-qt

A desktop tool to transcribe scanned documents. It shows an image and the editor for its text in one window.

## Language

**Image**:
A scanned page, stored as one image file.
_Avoid_: Picture, scan, page

**Transcript**:
The Markdown text that a person typed for one image. It is the file in the same directory with the same basename and the `.md` extension.
_Avoid_: Transcription, text file, document

**Working directory**:
The directory of the open image. Its images are the set that the navigation commands move through.
_Avoid_: Project, folder, document

**Root directory**:
The top directory that the explorer shows. The working directory is the root directory or one of its subdirectories.
_Avoid_: Initial path, archive, project

**Explorer**:
The side panel that shows the root directory as a tree of subdirectories and images.
_Avoid_: Side list, file browser, tree

**Tag**:
A short label that the user gives to an image, to find a group of images quickly. A tag belongs to the image, not to the transcript.
_Avoid_: Label, keyword, category

**Available tags**:
All the tags that an image below the root directory has.
_Avoid_: Tag list, vocabulary

**Adjustment**:
A change to how the image shows on the screen: brightness, contrast or color balance. An adjustment never changes the image file.
_Avoid_: Enhancement, filter, edit

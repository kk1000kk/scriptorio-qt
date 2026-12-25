from scriptorio_qt.convert import convert_rtf_transcripts, rtf_to_markdown, rtf_without_transcript

RTF = (
    rb"{\rtf1\ansi\ansicpg1252\deff0\deflang1036{\fonttbl{\f0\fnil\fcharset0 Times New Roman;}}"
    rb"{\colortbl ;\red0\green0\blue255;}" b"\r\n"
    rb"\viewkind4\uc1\pard\cf1\f0\fs24 1755 le d\'e9put\'e9 \b du\b0  roy \par" b"\r\n"
    rb"seconde ligne\par" b"\r\n}"
)


def test_rtf_to_markdown():
    assert rtf_to_markdown(RTF) == "1755 le député du roy\n\nseconde ligne\n"
    assert rtf_to_markdown(rb"{\rtf1\ansi }") == ""


def test_convert_keeps_existing_files(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "a.rtf").write_bytes(RTF)
    (sub / "b.RTF").write_bytes(RTF)
    (sub / "c.rtf").write_bytes(RTF)
    (sub / "c.md").write_text("my text", encoding="utf-8")
    (sub / "empty.rtf").write_bytes(rb"{\rtf1\ansi }")
    assert len(rtf_without_transcript(tmp_path)) == 3

    result = convert_rtf_transcripts(tmp_path)
    assert (result.converted, result.empty, result.failed) == (2, 1, [])
    assert (tmp_path / "a.md").read_bytes().decode("utf-8") == "1755 le député du roy\n\nseconde ligne\n"
    assert (sub / "b.md").exists()
    assert (sub / "c.md").read_text(encoding="utf-8") == "my text"
    assert (tmp_path / "a.rtf").read_bytes() == RTF
    assert not (sub / "empty.md").exists()
    assert convert_rtf_transcripts(tmp_path).converted == 0

from scriptorio_qt.convert import convert_files, convert_rtf_transcripts, rtf_to_markdown, rtf_without_transcript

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


def test_progress_and_cancel(tmp_path):
    for number in range(5):
        (tmp_path / f"{number}.rtf").write_bytes(RTF)
    (tmp_path / "0.MD").write_text("existing, other case", encoding="utf-8")
    counts = []
    pending = rtf_without_transcript(tmp_path, found=counts.append)
    assert len(pending) == 4 and counts == [4]

    reports = []
    result = convert_files(pending, lambda done, total: reports.append((done, total)), lambda: len(reports) >= 2)
    assert result.cancelled and result.converted == 2 and reports == [(1, 4), (2, 4)]
    assert len(rtf_without_transcript(tmp_path)) == 2  # the next run continues
    assert rtf_without_transcript(tmp_path, cancelled=lambda: True) == []


def test_fast_path_gives_the_striprtf_result():
    from striprtf.striprtf import rtf_to_text

    from scriptorio_qt.convert import _simple_rtf_to_text

    head = RTF.decode("ascii").split(" 1755")[0] + " "
    simple = [
        RTF.decode("ascii"),
        head + r"a\tab b\line c\'e9\'e0 \{x\} \\ \~\-\_ \b bold\b0\par" + "\r\n}\r\n\x00",
        head + r"text\par} text after the end",
        head + r"bad byte \'81 end\par}",
    ]
    for document in simple:
        assert _simple_rtf_to_text(document) == rtf_to_text(document, errors="replace"), document
    not_simple = [
        head + r"\u233 ?\par}",  # Unicode escape
        head + r"{\b group}\par}",  # nested group
        head + r"\bullet item\par}",  # a control word that is not in the list
        head.replace("ansicpg1252", "ansicpg1250") + r"x\par}",  # a different code page
        head.replace("fcharset0", "fcharset2") + r"x\par}",  # a font with a different character set
        head + r"no closing brace\par",
        "text before " + head + r"x\par}",
    ]
    for document in not_simple:
        assert _simple_rtf_to_text(document) is None, document

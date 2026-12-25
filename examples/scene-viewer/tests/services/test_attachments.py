"""Files of any type reach an agent, and only those that were attached."""

import io
import zipfile
from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import Image
from scene_viewer.errors import SceneError
from scene_viewer.services import attachments, talks


@pytest.fixture
def listed(tmp_path: Path) -> Path:
    return tmp_path / "chat/attached.json"


def _office(file: Path, parts: dict[str, str]) -> Path:
    with zipfile.ZipFile(file, "w") as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
    return file


def test_a_picture(tmp_path: Path, listed: Path) -> None:
    file = tmp_path / "plan été.png"
    Image.new("RGBA", (3000, 1000), (255, 0, 0, 0)).save(file)
    found = attachments.attach(file, listed)
    assert (found.kind, found.name) == ("image", "plan été.png")
    assert found.preview.startswith("data:image/jpeg;base64,")
    shown = attachments.read(file).picture
    assert shown
    image = Image.open(io.BytesIO(shown))
    assert image.size == (1568, 523)
    assert image.getpixel((5, 5)) == (255, 255, 255)  # transparent: white
    assert attachments.ready(file, tmp_path).read_bytes()[:2] == b"\xff\xd8"


def test_the_pages_of_a_pdf(tmp_path: Path, listed: Path) -> None:
    pdf = FPDF()
    pdf.set_font("helvetica")
    for word in ("Kitchen", "Garage"):
        pdf.add_page()
        pdf.cell(text=word)
    file = tmp_path / "program.pdf"
    pdf.output(str(file))
    found = attachments.attach(file, listed)
    assert (found.kind, found.pages) == ("pdf", 2)
    second = attachments.read(file, 2)
    assert "Page 2 of 2" in second.text
    assert "Garage" in second.text
    assert second.picture
    with pytest.raises(SceneError, match="2 pages"):
        attachments.read(file, 3)


def test_office_documents(tmp_path: Path) -> None:
    word = _office(
        tmp_path / "a.docx",
        {"word/document.xml": "<d xmlns:w='w'><w:p><w:t>Two </w:t>rooms</w:p></d>"},
    )
    assert attachments.read(word).text == "Two rooms"
    excel = _office(
        tmp_path / "a.xlsx",
        {
            "xl/workbook.xml": "<w><sheet name='Rooms'/></w>",
            "xl/sharedStrings.xml": "<s><si><t>Kitchen</t></si></s>",
            "xl/worksheets/sheet1.xml": "<w><row><c r='A1' t='s'><v>0</v></c>"
            "<c r='B1'><v>12.5</v></c></row></w>",
        },
    )
    assert attachments.read(excel).text == "# Rooms\nA1=Kitchen\tB1=12.5"
    bomb = _office(tmp_path / "b.docx", {"word/document.xml": "<!DOCTYPE a><a/>"})
    with pytest.raises(SceneError, match="cannot read"):
        attachments.read(bomb)


def test_the_others(tmp_path: Path, listed: Path) -> None:
    text = tmp_path / "notes.weird"
    text.write_text("é" * 100_000, "utf-8")
    assert attachments.attach(text, listed).kind == "text"
    assert attachments.read(text, 2).text.startswith("Part 2 of 2")
    data = tmp_path / "data.bin"
    data.write_bytes(b"\0\1\2")
    assert attachments.attach(data, listed).kind == "other"
    assert "3 bytes" in attachments.read(data).text
    liar = tmp_path / "liar.pdf"
    liar.write_bytes(b"no")
    assert attachments.attach(liar, listed).kind == "other"
    model = tmp_path / "house.ifc"
    model.write_text("", "utf-8")
    assert attachments.attach(model, listed).kind == "model"


def test_only_what_was_attached(tmp_path: Path, listed: Path) -> None:
    mine, secret = tmp_path / "mine.txt", tmp_path / "secret.txt"
    mine.write_text("yes", "utf-8")
    secret.write_text("no", "utf-8")
    attachments.attach(mine, listed)
    assert attachments.allowed(mine, listed) == mine.resolve()
    assert attachments.allowed(Path("mine.txt"), listed) == mine.resolve()
    for other in (secret, Path("secret.txt"), tmp_path / "x/../secret.txt"):
        with pytest.raises(SceneError, match="not attached"):
            attachments.allowed(other, listed)


def test_conversations_are_kept(tmp_path: Path) -> None:
    said = [{"kind": "mine", "text": "Été"}]
    talk = talks.Kept(id="a-1", title="A", assistant="codex", session="s", said=said)
    talks.keep(tmp_path, talk)
    assert talks.read(tmp_path, "a-1") == talk
    assert [line.title for line in talks.listed(tmp_path)] == ["A"]
    with pytest.raises(SceneError):
        talks.read(tmp_path, "../a-1")
    talks.forget(tmp_path, "a-1")
    assert not talks.listed(tmp_path)


def test_a_video(tmp_path: Path, listed: Path) -> None:
    from scene_viewer.services.video import Recorder  # noqa: PLC0415

    recorder = Recorder(tmp_path / "visit.mp4", fps=10)
    for i in range(20):
        frame = io.BytesIO()
        Image.new("RGB", (320, 200), "red" if i < 10 else "blue").save(frame, "JPEG")
        recorder.write(frame.getvalue())
    file = recorder.close()
    found = attachments.attach(file, listed)
    assert (found.kind, found.pages) == ("video", 13)
    assert found.preview
    shown = attachments.read(file).picture
    assert shown
    image = Image.open(io.BytesIO(shown)).convert("RGB")
    red, blue = (
        image.getpixel((5, 5)),
        image.getpixel((image.width - 5, image.height - 5)),
    )
    assert red[0] > 200
    assert red[2] < 60
    assert blue[2] > 200
    assert blue[0] < 60
    assert attachments.read(file, 13).picture
    liar = tmp_path / "a.mov"
    liar.write_bytes(b"no")
    assert attachments.attach(liar, listed).kind == "other"

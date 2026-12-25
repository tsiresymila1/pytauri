"""The files that the user gives to an agent: of any type, and only those.

Agents have no access to the disk. The app writes the list of what was attached, and the MCP
server reads from it what the agent asks: pictures as pictures, the pages of a PDF, the words of
an office document.
"""

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Literal

import imageio_ffmpeg
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from scene_viewer.errors import SceneError

VARIABLE = "SCENE_VIEWER_FILES"
LIST = "attached.json"
SIDE = 1568  # pixels: agents see no more than that
THUMB = 320
LETTERS = 60_000  # in one answer
LARGEST = 60_000_000  # bytes, of an office document once it is unpacked
MODELS = (
    *("ifc", "scene", "udatasmith", "glb", "gltf", "obj", "stl", "ply", "off"),
    *("pln", "pla", "bpn"),
)
OFFICE = ("docx", "pptx", "xlsx", "odt", "odp", "ods")

VIDEOS = ("mp4", "mov", "m4v", "webm", "mkv", "avi")
MOMENTS = 12  # pictures of a video

Kind = Literal["image", "video", "pdf", "model", "document", "text", "other"]


class Attachment(BaseModel):
    path: str
    name: str
    size: int
    kind: Kind
    pages: int = 0
    preview: str = ""  # a small JPEG, as a data: URL


class Reading(BaseModel):
    text: str
    picture: bytes | None = None  # JPEG


def attach(path: Path, listed: Path) -> Attachment:
    """From now on, agents may read it."""
    try:
        file = path.resolve(strict=True)
        size = file.stat().st_size
    except OSError as e:
        raise SceneError(f"cannot read {path.name}: {e.strerror}") from None
    if not file.is_file():
        raise SceneError(f"{path.name} is a folder: attach its files")
    kind, pages, small = _kind(file), 0, None
    try:
        if kind == "image":
            small = picture(file, THUMB)
        elif kind == "video":
            small, pages = _moment(file, 0.0, THUMB), MOMENTS + 1
        elif kind == "pdf":
            small, _, pages = _page(file, 1, THUMB)
    except SceneError:
        kind = "other"  # its name lies
    known = _listed(listed)
    if str(file) not in known:
        listed.parent.mkdir(parents=True, exist_ok=True)
        listed.write_text(json.dumps([*known, str(file)]), "utf-8")
    return Attachment(
        path=str(file),
        name=file.name,
        size=size,
        kind=kind,
        pages=pages,
        preview=_url(small) if small else "",
    )


def large(file: Path) -> str:
    """As agents see it, for the page: its first page, or its moments."""
    if _kind(file) == "video":
        return _url(sheet(file))
    shown = read(file).picture
    if not shown:
        raise SceneError("there is no picture of this file")
    return _url(shown)


def told(files: list[Attachment]) -> str:
    """What the agent is told about them."""
    lines = []
    for file in files:
        how = "`open_file` shows it" if file.kind == "model" else "`read_attachment`"
        pages = f", {file.pages} pages" if file.pages else ""
        if file.kind == "video":
            pages = ", its moments side by side are shown here"
        lines.append(f"- {file.path} ({file.kind}{pages}): {how}")
    return "Attached files:\n" + "\n".join(lines)


def allowed(path: Path, listed: Path) -> Path:
    """The file, if the user attached it. Its name alone is enough."""
    known = [Path(p) for p in _listed(listed)]
    for file in reversed(known):
        if path in (file, Path(file.name)) or path.expanduser().resolve() == file:
            return file
    names = ", ".join(file.name for file in known) or "nothing"
    raise SceneError(f"this file is not attached; there is {names}")


def from_agent(path: str) -> Path:
    """The same, in the MCP server."""
    listed = os.environ.get(VARIABLE)
    if not listed:
        raise SceneError("files are attached in the chat of the app")
    return allowed(Path(path), Path(listed))


def read(file: Path, page: int = 1) -> Reading:
    kind = _kind(file)
    if kind == "image":
        return Reading(text=file.name, picture=picture(file))
    if kind == "video":
        return _seen(file, page)
    if kind == "pdf":
        shown, words, pages = _page(file, page)
        return Reading(text=f"Page {page} of {pages}.\n\n{words}", picture=shown)
    if kind == "model":
        return Reading(text="A 3D model: `open_file` shows it in the app.")
    if kind == "document":
        return _part(_words(file), page)
    if kind == "text":
        return _part(file.read_text("utf-8", "replace"), page)
    if zipfile.is_zipfile(file):
        with zipfile.ZipFile(file) as archive:
            names = archive.namelist()
        return _part("An archive with:\n" + "\n".join(names), page)
    size = file.stat().st_size
    return Reading(
        text=f"{file.name}, {size} bytes: neither a picture, a text nor a document"
    )


def picture(file: Path, side: int = SIDE) -> bytes:
    """A JPEG that an agent, or the page, can show."""
    try:
        with Image.open(file) as opened:
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((side, side))
            return _jpeg(image)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as e:
        raise SceneError(f"cannot read the picture {file.name}: {e}") from None


def ready(file: Path, folder: Path) -> Path:
    """The picture in a file of its own, since one of the agents only takes a path."""
    stat = file.stat()
    key = hashlib.sha1(f"{file}|{stat.st_mtime_ns}".encode()).hexdigest()[:16]
    out = folder / "seen" / f"{key}.jpg"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(sheet(file) if _kind(file) == "video" else picture(file))
    return out


def _listed(file: Path) -> list[str]:
    try:
        return json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return []


def _kind(file: Path) -> Kind:
    end = file.suffix.lower().lstrip(".")
    if end in MODELS:
        return "model"
    if end == "pdf":
        return "pdf"
    if end in VIDEOS:
        return "video"
    if end in OFFICE:
        return "document"
    try:
        with Image.open(file):
            return "image"
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        pass
    with file.open("rb") as opened:
        start = opened.read(4096)
    if b"\0" in start:
        return "other"
    try:
        start.decode("utf-8")
    except UnicodeDecodeError as e:
        # a letter cut at the end is not an error
        return "text" if e.start > len(start) - 4 else "other"
    return "text"


def _page(file: Path, page: int, side: int = SIDE) -> tuple[bytes, str, int]:
    """A page of a PDF: its picture, its words, and how many there are."""
    import pypdfium2 as pdfium  # noqa: PLC0415 - only for those who attach a PDF

    try:
        document = pdfium.PdfDocument(file)
    except pdfium.PdfiumError as e:
        raise SceneError(f"cannot read {file.name}: {e}") from None
    try:
        pages = len(document)
        if not 1 <= page <= pages:
            raise SceneError(f"{file.name} has {pages} pages")
        sheet = document[page - 1]
        scale = min(side / max(sheet.get_size()), 6)
        image = sheet.render(scale=scale).to_pil()
        words = sheet.get_textpage().get_text_bounded()
        return _jpeg(image), words[:LETTERS], pages
    finally:
        document.close()


def _seen(file: Path, page: int) -> Reading:
    """A video: all of it in one picture, then each of its moments, large."""
    if page > MOMENTS + 1:
        raise SceneError(f"it has {MOMENTS + 1} pages")
    if page > 1:
        part = (page - 2) / (MOMENTS - 1)
        said = f"Moment {page - 1} of {MOMENTS}."
        return Reading(text=said, picture=_moment(file, part, SIDE))
    said = (
        f"A video, in {MOMENTS} moments from left to right. Pages 2 to {MOMENTS + 1} "
        "show each one, large."
    )
    return Reading(text=said, picture=sheet(file))


def sheet(file: Path) -> bytes:
    """The moments of a video, side by side."""
    pictures = []
    for i in range(MOMENTS):
        moment = _moment(file, i / (MOMENTS - 1), SIDE // 3)
        with Image.open(io.BytesIO(moment)) as opened:
            pictures.append(opened.convert("RGB"))
    wide, high = pictures[0].size
    whole = Image.new("RGB", (wide * 3, high * 4))
    for i, picture_ in enumerate(pictures):
        whole.paste(picture_, (i % 3 * wide, i // 3 * high))
    return _jpeg(whole)


def _moment(file: Path, part: float, side: int) -> bytes:
    """A picture of a video. `part`: 0 is its start, 1 its end."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    told = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(file)],
        capture_output=True,
        check=False,
        creationflags=hidden,
    ).stderr.decode("utf-8", "replace")
    length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", told)
    hours, minutes, seconds = (
        (float(v) for v in length.groups()) if length else (0, 0, 0)
    )
    last = max(0.0, hours * 3600 + minutes * 60 + seconds - 0.2)
    # fmt: off
    done = subprocess.run(
        [
            ffmpeg, "-v", "error", "-ss", f"{part * last:.2f}", "-i", str(file),
            "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-",
        ],
        capture_output=True, check=False, creationflags=hidden,
    )
    # fmt: on
    try:
        with Image.open(io.BytesIO(done.stdout)) as opened:
            image = opened.convert("RGB")
    except (OSError, UnidentifiedImageError):
        raise SceneError(f"cannot read the video {file.name}") from None
    image.thumbnail((side, side))
    return _jpeg(image)


def _part(text: str, part: int) -> Reading:
    """A long text comes in parts."""
    parts = max(1, -(-len(text) // LETTERS))
    if not 1 <= part <= parts:
        raise SceneError(f"it has {parts} parts")
    shown = text[(part - 1) * LETTERS : part * LETTERS]
    return Reading(text=shown if parts == 1 else f"Part {part} of {parts}.\n\n{shown}")


def _words(file: Path) -> str:
    """The text of an office document: they are archives of XML files."""
    end = file.suffix.lower()
    try:
        with zipfile.ZipFile(file) as archive:
            if sum(i.file_size for i in archive.infolist()) > LARGEST:
                raise SceneError(f"{file.name} is too large")
            if end == ".xlsx":
                return _sheets(archive)
            wanted = {
                ".docx": r"word/(document|footnotes)\.xml",
                ".pptx": r"ppt/slides/slide\d+\.xml",
            }.get(end, r"content\.xml")
            names = [n for n in archive.namelist() if re.fullmatch(wanted, n)]
            names.sort(key=lambda n: [int(d) for d in re.findall(r"\d+", n)])
            return "\n\n".join(_paragraphs(archive.read(n)) for n in names)
    except (zipfile.BadZipFile, ET.ParseError, KeyError) as e:
        raise SceneError(f"cannot read {file.name}: {e}") from None


def _paragraphs(xml: bytes) -> str:
    lines = []
    for element in _parsed(xml).iter():
        if _local(element) in ("p", "h"):
            line = "".join(element.itertext()).strip()
            if line:
                lines.append(line)
    return "\n".join(lines)


def _sheets(archive: zipfile.ZipFile) -> str:
    names = archive.namelist()
    shared: list[str] = []
    if "xl/sharedStrings.xml" in names:
        root = _parsed(archive.read("xl/sharedStrings.xml"))
        shared = ["".join(i.itertext()) for i in root if _local(i) == "si"]
    book = _parsed(archive.read("xl/workbook.xml"))
    titles = [e.get("name", "") for e in book.iter() if _local(e) == "sheet"]
    files = [n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
    files.sort(key=lambda n: int(re.findall(r"\d+", n)[-1]))
    out = []
    for i, name in enumerate(files):
        out.append(f"# {titles[i] if i < len(titles) else name}")
        for row in _parsed(archive.read(name)).iter():
            if _local(row) == "row":
                cells = [f"{c.get('r', '')}={_cell(c, shared)}" for c in row]
                out.append("\t".join(c for c in cells if not c.endswith("=")))
    return "\n".join(out)


def _cell(cell: ET.Element, shared: list[str]) -> str:
    value = next((e.text or "" for e in cell if _local(e) == "v"), "")
    if cell.get("t") == "s" and value.isdigit() and int(value) < len(shared):
        return shared[int(value)]
    if cell.get("t") == "inlineStr":
        return "".join(cell.itertext())
    return value


def _parsed(xml: bytes) -> ET.Element:
    if b"<!DOCTYPE" in xml[:2000] or b"<!ENTITY" in xml:
        raise ET.ParseError("entities are not read")  # they may explode
    return ET.fromstring(xml)


def _local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _jpeg(image: Image.Image) -> bytes:
    if image.mode not in ("RGB", "L"):
        # what is transparent is white, as on paper
        above = image.convert("RGBA")
        image = Image.new("RGB", above.size, "white")
        image.paste(above, mask=above.getchannel("A"))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()


def _url(jpeg: bytes) -> str:
    return f"data:image/jpeg;base64,{base64.b64encode(jpeg).decode()}"

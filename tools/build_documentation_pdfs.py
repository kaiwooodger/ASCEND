"""Build a downloadable PDF for every repository Markdown document.

Run from any directory: python tools/build_documentation_pdfs.py
Use --check in CI to fail when committed PDFs or the catalog are stale.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import textwrap
from pathlib import Path

import markdown
from bs4 import BeautifulSoup, NavigableString, Tag
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "docs" / "pdf"
CATALOG = ROOT / "docs" / "PDF_DOWNLOADS.md"
RECORDS_DIR = ROOT / "docs" / "records"
PAGE_WIDTH = 595.28
PAGE_HEIGHT = 841.89
MARGIN = 48
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
# Increment when PDF rendering changes. Catalog layout changes do not alter PDFs.
PDF_RENDERER_VERSION = b"1"


def sources() -> list[Path]:
    """List repository Markdown sources, excluding the generated PDF catalog."""
    roots = [ROOT, ROOT / "docs", ROOT / "validation"]
    found = set()
    for directory in roots:
        iterator = directory.glob("*.md") if directory == ROOT else directory.rglob("*.md")
        found.update(path for path in iterator if path != CATALOG and RECORDS_DIR not in path.parents)
    return sorted(found, key=lambda path: str(path.relative_to(ROOT)).casefold())


def register_font() -> str:
    """Register a Unicode font for the current build platform."""
    candidates = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    )
    for path in candidates:
        if path.exists():
            pdfmetrics.registerFont(TTFont("DocumentSans", str(path)))
            return "DocumentSans"
    return "Helvetica"


def inline(node: Tag | NavigableString) -> str:
    """Convert Markdown inline markup to ReportLab paragraph markup."""
    if isinstance(node, NavigableString):
        return html.escape(str(node).replace("\n", " "))
    content = "".join(inline(child) for child in node.children)
    if node.name in {"strong", "b"}:
        return f"<b>{content}</b>"
    if node.name in {"em", "i"}:
        return f"<i>{content}</i>"
    if node.name == "br":
        return "<br/>"
    if node.name == "code":
        return f'<font color="#304b72">{content}</font>'
    if node.name == "a":
        target = str(node.get("href", ""))
        if target.startswith(("https://", "http://", "mailto:")):
            return f'<link href="{html.escape(target, quote=True)}">{content}</link>'
        return content
    if node.name == "img":
        return html.escape(str(node.get("alt", "Image")))
    return content


def source_signature(source: Path) -> str:
    """Identify a PDF's source and rendering version."""
    digest = hashlib.sha256()
    digest.update(PDF_RENDERER_VERSION)
    digest.update(source.read_bytes())
    return digest.hexdigest()


def create_pdf(source: Path, font: str) -> bytes:
    """Render one Markdown source as a paginated PDF byte string."""
    content = source.read_text(encoding="utf-8")
    rendered = markdown.markdown(content, extensions=["tables", "fenced_code", "sane_lists", "toc"])
    soup = BeautifulSoup(rendered, "html.parser")
    base = getSampleStyleSheet()
    body = ParagraphStyle("DocBody", parent=base["BodyText"], fontName=font, fontSize=9,
                          leading=13.2, spaceAfter=7, splitLongWords=1)
    styles = {
        "p": body,
        "h1": ParagraphStyle("H1", parent=body, fontSize=19, leading=24, spaceBefore=3, spaceAfter=13, textColor=colors.HexColor("#233b60")),
        "h2": ParagraphStyle("H2", parent=body, fontSize=14, leading=18, spaceBefore=15, spaceAfter=8, textColor=colors.HexColor("#233b60")),
        "h3": ParagraphStyle("H3", parent=body, fontSize=11, leading=15, spaceBefore=11, spaceAfter=6, textColor=colors.HexColor("#233b60")),
        "h4": ParagraphStyle("H4", parent=body, fontSize=9.5, leading=14, spaceBefore=9, spaceAfter=5),
        "code": ParagraphStyle("Code", parent=body, fontSize=7.5, leading=11, leftIndent=8,
                               backColor=colors.HexColor("#f2f4f7"), spaceBefore=5, spaceAfter=9),
        "cell": ParagraphStyle("Cell", parent=body, fontSize=7.4, leading=10, spaceAfter=0),
    }
    story = []

    def add(node: Tag, depth: int = 0) -> None:
        """Append one rendered Markdown block to the PDF story."""
        name = node.name
        if name == "p" and node.find("img"):
            caption = inline(node).strip()
            if caption:
                story.append(Paragraph(caption, body))
            for picture in node.find_all("img"):
                add(picture, depth)
        elif name in styles and name != "cell":
            value = inline(node).strip()
            if value:
                story.append(Paragraph(value, styles[name]))
        elif name in {"ul", "ol"}:
            for number, item in enumerate(node.find_all("li", recursive=False), 1):
                prefix = f"{number}. " if name == "ol" else "• "
                parts = [child for child in item.children if not (isinstance(child, Tag) and child.name in {"ul", "ol"})]
                value = "".join(inline(child) for child in parts).strip()
                if value:
                    bullet = ParagraphStyle(f"Bullet{depth}", parent=body, leftIndent=12 + 13 * depth,
                                             firstLineIndent=-10, spaceAfter=3)
                    story.append(Paragraph(html.escape(prefix) + value, bullet))
                for nested in item.find_all(["ul", "ol"], recursive=False):
                    add(nested, depth + 1)
        elif name == "pre":
            code = node.get_text().rstrip("\n")
            lines = []
            for line in code.splitlines():
                lines.extend(textwrap.wrap(line.expandtabs(4), width=92, break_long_words=True,
                                           break_on_hyphens=False, replace_whitespace=False,
                                           drop_whitespace=False) or [""])
            for start in range(0, len(lines), 45):
                chunk = "<br/>".join(html.escape(line).replace(" ", "&nbsp;") for line in lines[start:start + 45])
                story.append(Paragraph(chunk, styles["code"]))
        elif name == "table":
            rows = []
            for row in node.find_all("tr"):
                cells = row.find_all(["th", "td"], recursive=False)
                rows.append([Paragraph(inline(cell) or " ", styles["cell"]) for cell in cells])
            if rows:
                width = max(map(len, rows))
                rows = [row + [""] * (width - len(row)) for row in rows]
                table = Table(rows, colWidths=[CONTENT_WIDTH / width] * width, repeatRows=1 if node.find("th") else 0)
                table.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#ccd4df")),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#edf2f8")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]))
                story.extend([Spacer(1, 5), table, Spacer(1, 9)])
        elif name == "img":
            target = source.parent / str(node.get("src", ""))
            if target.is_file():
                try:
                    image = ImageReader(str(target))
                    width, height = image.getSize()
                    scale = min(CONTENT_WIDTH / width, 490 / height, 1)
                    story.append(Image(str(target), width=width * scale, height=height * scale))
                    story.append(Spacer(1, 8))
                except Exception:
                    story.append(Paragraph(f"[Image: {html.escape(str(target.name))}]", body))
        elif name == "hr":
            story.append(Spacer(1, 12))
        else:
            for child in node.children:
                if isinstance(child, Tag):
                    add(child, depth)

    for element in soup.contents:
        if isinstance(element, Tag):
            add(element)

    stream = io.BytesIO()
    title = source.relative_to(ROOT).as_posix()
    doc = BaseDocTemplate(stream, pagesize=(PAGE_WIDTH, PAGE_HEIGHT), leftMargin=MARGIN,
                          rightMargin=MARGIN, topMargin=55, bottomMargin=52,
                          title=title, author="ASCEND project", subject=source_signature(source),
                          pageCompression=1, invariant=1)
    frame = Frame(MARGIN, 52, CONTENT_WIDTH, PAGE_HEIGHT - 107, leftPadding=0,
                  rightPadding=0, topPadding=0, bottomPadding=0)

    def footer(canvas, current_doc):
        """Label each page with its source path and page number."""
        canvas.setFont(font, 7.5)
        canvas.setFillColor(colors.HexColor("#667386"))
        canvas.drawString(MARGIN, 32, title)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 32, str(current_doc.page))

    doc.addPageTemplates(PageTemplate(id="document", frames=[frame], onPage=footer))
    doc.build(story)
    return stream.getvalue()


def catalog_pages(paths: list[Path]) -> dict[Path, bytes]:
    """Build the short PDF catalog and separate engineering and release indexes."""
    sections = {"Current guides": [], "Repository files": [], "Validation records": [],
                "Engineering records": [], "Release records": []}
    current = {"index.md", "PHANTOM_DEMO.md", "MEDICAL_PHYSICIST_GUIDE.md",
               "JOSS_REVIEWER_GUIDE.md", "SMOKE_TEST.md", "DICOM_INGESTION_V2.md",
               "ECLIPSE_DVH_IMPORT.md", "ECLIPSE_DVH_VALIDATION.md",
               "AUXILIARY_DOSE_RESAMPLING.md", "LAYER21_SUPPORTING_OUTPUTS.md",
               "LAYER31_LQ_BED_EQD2.md", "LAYER32_NONLOCAL_EFFECT.md", "VALIDATION_STATUS.md",
               "CODE_DOCUMENTATION.md", "CONTRIBUTOR_WORKFLOW.md", "SYNTHETIC_WALKTHROUGH.md",
               "LAYER22_SPATIAL_PVDR.md", "SCIENTIFIC_KERNELS.md", "API_REFERENCE.md"}
    for path in paths:
        rel = path.relative_to(ROOT)
        pdf = Path("pdf") / rel.with_suffix(".pdf")
        heading = next((line.lstrip("# ").strip() for line in path.read_text(encoding="utf-8").splitlines()
                        if line.startswith("# ")), rel.stem.replace("_", " "))
        link = pdf.as_posix()
        section = None
        if rel.parts[0] == "validation":
            section = "Validation records"
        elif rel.parts[0] != "docs":
            section = "Repository files"
        elif len(rel.parts) == 2 and rel.name in current:
            section = "Current guides"
        elif rel.name.startswith("RELEASE_"):
            section = "Release records"
        else:
            section = "Engineering records"
        if section in {"Engineering records", "Release records"}:
            link = "../" + link
        sections[section].append(f"- [{heading} (PDF)]({link}) - `{rel.as_posix()}`")

    intro = ["# Download documentation as PDF", "", "Each link downloads one complete document. PDFs are generated from repository Markdown files.", ""]
    main = intro.copy()
    for heading in ("Current guides", "Repository files", "Validation records"):
        main.extend([f"## {heading}", "", *sections[heading], ""])
    main.extend(["## Historical records", "", "Engineering and release PDFs have separate indexes:", "",
                 "- [Engineering records](records/engineering.md)",
                 "- [Release records](records/releases.md)", ""])
    overview = ["# Historical records", "", "These records document earlier engineering work and named releases. Use current guidance for the active ASCEND version.", "",
                "- [Engineering records](engineering.md)", "- [Release records](releases.md)",
                "- [Current documentation PDFs](../PDF_DOWNLOADS.md)", ""]
    engineering = ["# Engineering records", "", "Historical audits, architecture, performance, and workflow reports. These records retain their original version and context.", "",
                   "[Back to historical records](index.md)", "", *sections["Engineering records"], ""]
    releases = ["# Release records", "", "Release and freeze records for named ASCEND versions. A record does not by itself establish a published Git tag.", "",
                "[Back to historical records](index.md)", "", *sections["Release records"], ""]
    return {CATALOG: "\n".join(main).encode("utf-8"),
            RECORDS_DIR / "index.md": "\n".join(overview).encode("utf-8"),
            RECORDS_DIR / "engineering.md": "\n".join(engineering).encode("utf-8"),
            RECORDS_DIR / "releases.md": "\n".join(releases).encode("utf-8")}


def main() -> None:
    """Build PDFs, or check that committed PDFs match their sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if generated files differ from committed files")
    args = parser.parse_args()
    paths = sources()
    font = register_font()
    stale = []
    expected = {PDF_DIR / path.relative_to(ROOT).with_suffix(".pdf"): path for path in paths}
    for destination, source in expected.items():
        current = False
        if args.check and destination.exists():
            try:
                reader = PdfReader(destination)
                current = bool(reader.pages) and reader.metadata.subject == source_signature(source)
            except Exception:
                pass
        if not current:
            stale.append(destination.relative_to(ROOT).as_posix())
            if not args.check:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(create_pdf(source, font))
    for page, content in catalog_pages(paths).items():
        if not page.exists() or page.read_bytes() != content:
            stale.append(page.relative_to(ROOT).as_posix())
            if not args.check:
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_bytes(content)
    extra = set(PDF_DIR.rglob("*.pdf")) - set(expected)
    for path in sorted(extra):
        stale.append(path.relative_to(ROOT).as_posix())
        if not args.check:
            path.unlink()
    if args.check and stale:
        raise SystemExit("Outdated documentation PDFs or catalog:\n" + "\n".join(stale))
    print(f"{'Checked' if args.check else 'Built'} {len(paths)} documentation PDFs")


if __name__ == "__main__":
    main()

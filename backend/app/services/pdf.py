"""Dependency-free PDF rendering for tabular exports.

The service writes a minimal PDF 1.4 document using the built-in Helvetica
fonts, so exports work without pulling in a heavyweight rendering dependency.
"""

from __future__ import annotations

import textwrap
from collections.abc import Sequence

PAGE_WIDTH = 842
PAGE_HEIGHT = 595
MARGIN = 32
TITLE_SIZE = 15
SUBTITLE_SIZE = 8.5
BODY_SIZE = 7.5
LINE_HEIGHT = 9.5
ROW_PADDING = 3.5


def _escape(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _text(x: float, y: float, text: str, *, bold: bool = False, size: float = BODY_SIZE) -> str:
    font = "F2" if bold else "F1"
    return f"BT /{font} {size:.1f} Tf {x:.1f} {y:.1f} Td ({_escape(text)}) Tj ET"


class _Paginator:
    def __init__(self) -> None:
        self.pages: list[list[str]] = []
        self._current: list[str] = []
        self._y = PAGE_HEIGHT - MARGIN
        self.pages.append(self._current)

    def new_page(self) -> None:
        self._current = []
        self.pages.append(self._current)
        self._y = PAGE_HEIGHT - MARGIN

    @property
    def y(self) -> float:
        return self._y

    def advance(self, height: float) -> None:
        self._y -= height

    def write(self, command: str) -> None:
        self._current.append(command)

    def ensure_space(self, height: float) -> None:
        if self._y - height < MARGIN + 14:
            self.new_page()

    def finalize(self) -> list[bytes]:
        total = len(self.pages)
        streams: list[bytes] = []
        for index, commands in enumerate(self.pages, start=1):
            footer = _text(
                PAGE_WIDTH - MARGIN - 52,
                MARGIN - 12,
                f"Page {index} of {total}",
                size=7,
            )
            streams.append(("\n".join([*commands, footer])).encode("latin-1"))
        return streams


def _wrap_cell(text: str, width_points: float) -> list[str]:
    max_chars = max(int(width_points / (BODY_SIZE * 0.52)), 6)
    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        lines.extend(textwrap.wrap(paragraph, width=max_chars) or [""])
    return lines


def render_table_pdf(
    *,
    title: str,
    subtitle: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    column_widths: Sequence[float],
) -> bytes:
    """Render a titled, paginated table as a complete PDF document."""
    if len(headers) != len(column_widths):
        raise ValueError("Each column needs a width fraction.")

    usable = PAGE_WIDTH - (MARGIN * 2)
    widths = [fraction * usable for fraction in column_widths]
    positions: list[float] = []
    cursor = MARGIN
    for width in widths:
        positions.append(cursor)
        cursor += width

    page = _Paginator()
    page.write(_text(MARGIN, page.y - TITLE_SIZE, title, bold=True, size=TITLE_SIZE))
    page.advance(TITLE_SIZE + 6)
    page.write(_text(MARGIN, page.y - SUBTITLE_SIZE, subtitle, size=SUBTITLE_SIZE))
    page.advance(SUBTITLE_SIZE + 10)

    def draw_header() -> None:
        for header, x in zip(headers, positions, strict=True):
            page.write(_text(x, page.y - BODY_SIZE, header, bold=True, size=BODY_SIZE))
        page.write(
            f"0.6 w {MARGIN:.1f} {page.y - BODY_SIZE - 3:.1f} m "
            f"{PAGE_WIDTH - MARGIN:.1f} {page.y - BODY_SIZE - 3:.1f} l S"
        )
        page.advance(BODY_SIZE + 8)

    draw_header()

    if not rows:
        page.write(_text(MARGIN, page.y - BODY_SIZE, "No records matched this export."))
        page.advance(BODY_SIZE + 6)

    for row in rows:
        cells = [
            _wrap_cell("" if value is None else str(value), width)
            for value, width in zip(row, widths, strict=False)
        ]
        row_height = (max(len(cell) for cell in cells) * LINE_HEIGHT) + ROW_PADDING
        if page.y - row_height < MARGIN + 14:
            page.new_page()
            draw_header()
        baseline = page.y - BODY_SIZE
        for lines, x in zip(cells, positions, strict=True):
            for offset, line in enumerate(lines):
                page.write(_text(x, baseline - (offset * LINE_HEIGHT), line))
        page.advance(row_height)

    return _assemble(page.finalize())


def _assemble(page_streams: list[bytes]) -> bytes:
    kids = " ".join(f"{5 + 2 * index} 0 R" for index in range(len(page_streams)))
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_streams)} >>".encode("latin-1"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for index, stream in enumerate(page_streams):
        page_number = 5 + 2 * index
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {page_number + 1} 0 R >>"
            ).encode("latin-1")
        )
        objects.append(
            b"<< /Length "
            + str(len(stream)).encode("latin-1")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )

    document = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(document))
        document += f"{number} 0 obj\n".encode("latin-1") + body + b"\nendobj\n"

    xref_position = len(document)
    document += f"xref\n0 {len(objects) + 1}\n".encode("latin-1")
    document += b"0000000000 65535 f \n"
    for offset in offsets:
        document += f"{offset:010d} 00000 n \n".encode("latin-1")
    document += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_position}\n%%EOF\n"
    ).encode("latin-1")
    return bytes(document)


def rows_to_csv(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


__all__ = ["render_table_pdf", "rows_to_csv"]

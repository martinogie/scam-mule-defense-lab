"""Tiny PDF writer for tests: text at exact positions and horizontal rules, no extra libraries.

Coordinates are given the way pdfplumber reports them (x from the left, `top` from the top of a
792-point page), so a test can place words exactly where a real report has them.
"""

from __future__ import annotations

from collections.abc import Sequence

PAGE_HEIGHT = 792

# ("text", x, top, "words") places text; ("rule", x0, top, x1) draws a horizontal line.
Op = tuple[str, float, float, str | float]


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: Sequence[Sequence[Op]], font_size: int = 9) -> bytes:
    objects: list[str] = ["<< /Type /Catalog /Pages 2 0 R >>", ""]  # pages object filled below
    font_id = 3
    # WinAnsi (Windows-1252) covers the footnote marks real reports use: § † ‡.
    objects.append(
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    page_ids = []
    for ops in pages:
        stream = []
        for kind, x, top, value in ops:
            # PDF y is the text baseline, measured from the bottom of the page.
            y = PAGE_HEIGHT - top - font_size
            if kind == "text":
                text = _escape(str(value))
                stream.append(f"BT /F1 {font_size} Tf {x:.2f} {y:.2f} Td ({text}) Tj ET")
            else:
                line_y = PAGE_HEIGHT - top
                stream.append(f"0.5 w {x:.2f} {line_y:.2f} m {float(value):.2f} {line_y:.2f} l S")
        content = "\n".join(stream)
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
        content_id = len(objects)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {PAGE_HEIGHT}] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        )
        page_ids.append(len(objects))
    kids = " ".join(f"{i} 0 R" for i in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>"

    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out.encode("cp1252")))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out.encode("cp1252"))
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("cp1252")


def text_lines(
    lines: Sequence[str], left: float = 50, first_top: float = 60, step: float = 14
) -> list[Op]:
    """Plain lines of text down the page (for pages read as text, not by position)."""
    return [("text", left, first_top + i * step, line) for i, line in enumerate(lines)]

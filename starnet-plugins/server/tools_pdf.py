"""PDF to Excel: pull tables out of a PDF into a real .xlsx workbook."""
from __future__ import annotations

import io
import ipaddress
import os
import re
import socket
from urllib.parse import urlparse

import httpx
import pdfplumber
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import BaseModel, Field

from common import user_error, NOAUTH_META, inquiry_url, log_event, new_run_id, safe_filename, save_file

def common_env() -> str:
    import common
    return common.ENV


MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 200
NUM_RE = re.compile(r"^\(?-?[$€£]?\s?\d{1,3}(?:,\d{3})*(?:\.\d+)?%?\)?$|^\(?-?[$€£]?\s?\d+(?:\.\d+)?%?\)?$")


class PdfFile(BaseModel):
    download_url: str = Field(description="HTTPS URL the PDF can be downloaded from")
    file_id: str | None = None
    mime_type: str | None = None
    file_name: str | None = None


class SheetInfo(BaseModel):
    sheet: str
    page: int
    rows: int
    columns: int
    method: str = Field(description="'ruled' = table with drawn lines, 'aligned' = columns inferred from text alignment")


class PdfResult(BaseModel):
    source_file: str
    pages_read: int
    tables_found: int
    total_rows: int
    sheets: list[SheetInfo]
    preview_sheet: str | None = None
    preview_rows: list[list[str]] = Field(description="First rows of the first table so the user can check the extraction")
    warnings: list[str]
    spreadsheet_url: str | None = Field(None, description="Download link for the Excel workbook. Give this link to the user.")
    link_expires_in_days: int = 7
    help_url: str


def _check_public_https(url: str) -> None:
    u = urlparse(url)
    if os.environ.get("STARNET_ALLOW_LOCAL_FETCH") == "1" and common_env() != "prod":
        return  # local test fixtures only; never honoured on the public host
    if u.scheme != "https" or not u.hostname:
        raise ValueError("The PDF link must be an https:// URL.")
    for info in socket.getaddrinfo(u.hostname, 443):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("The PDF link points to a private network address and cannot be fetched.")


def fetch_pdf(url: str) -> bytes:
    _check_public_https(url)
    with httpx.Client(follow_redirects=False, timeout=30) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            chunks, size = [], 0
            for chunk in resp.iter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("The PDF is larger than 25 MB.")
                chunks.append(chunk)
    data = b"".join(chunks)
    if not data.lstrip().startswith(b"%PDF"):
        raise ValueError("That file is not a PDF.")
    return data


def to_cell(text: str | None):
    """Turn '1,234.50', '(45.00)', '$12', '8%' into numbers; leave everything else as text."""
    if text is None:
        return None
    t = " ".join(str(text).split())
    if not t:
        return None
    if NUM_RE.match(t) and not re.fullmatch(r"0\d+", t):
        neg = t.startswith("(") and t.endswith(")")
        core = re.sub(r"[()$€£,\s]", "", t)
        pct = core.endswith("%")
        try:
            val = float(core.rstrip("%"))
        except ValueError:
            return t
        if pct:
            return t  # keep percentages as written
        val = -val if neg else val
        return int(val) if val.is_integer() and "." not in core else val
    return t


def extract_tables(data: bytes, pages: str | None = None):
    """Return (tables, pages_read, warnings). Each table: dict(page, rows, method)."""
    warnings: list[str] = []
    tables = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        n = len(pdf.pages)
        wanted = _parse_pages(pages, n)
        if len(wanted) > MAX_PAGES:
            warnings.append(f"Only the first {MAX_PAGES} pages were read.")
            wanted = wanted[:MAX_PAGES]
        text_chars = 0
        for idx in wanted:
            page = pdf.pages[idx]
            text_chars += len(page.chars)
            ruled = [t for t in page.find_tables() if (r := t.extract()) and len(r) >= 2 and max(len(x) for x in r) >= 2]
            found = [(t.bbox[1], t.extract(), "ruled") for t in ruled]
            # Look for unruled (text-aligned) tables in the vertical bands not covered by ruled tables.
            edges = [0.0] + [v for t in sorted(ruled, key=lambda t: t.bbox[1]) for v in (t.bbox[1], t.bbox[3])] + [float(page.height)]
            for top, bottom in zip(edges[0::2], edges[1::2]):
                if bottom - top < 40:
                    continue
                alt = _aligned_table(page.crop((0, top, page.width, bottom)))
                if alt:
                    found.append((top, alt, "aligned"))
            found.sort(key=lambda f: f[0])
            for _, rows, method in found:
                tables.append({"page": idx + 1, "rows": rows, "method": method})
        if text_chars == 0:
            warnings.append("This PDF has no text layer (it looks scanned). Scanned PDFs need OCR, which this tool does not do.")
    return tables, len(wanted), warnings


def _aligned_table(region):
    """Infer a table from text alignment. Returns rows, or None if the region does not look tabular."""
    words = region.extract_words()
    if len(words) < 6:
        return None
    alt = region.extract_table({"vertical_strategy": "text", "horizontal_strategy": "text",
                                "snap_tolerance": 4, "join_tolerance": 4, "intersection_tolerance": 5})
    if not alt:
        return None
    alt = [r for r in alt if any((c or "").strip() for c in r)]
    if not alt:
        return None
    keep = [i for i in range(max(len(r) for r in alt)) if any((r[i] or "").strip() for r in alt if i < len(r))]
    alt = [[r[i] if i < len(r) else None for i in keep] for r in alt]
    # Keep the block of consecutive rows that fill at least 2 columns; drop headings and stray lines around it.
    dense = [sum(1 for c in r if (c or "").strip()) >= 2 for r in alt]
    best, cur = (0, 0), None
    for i, d in enumerate(dense + [False]):
        if d and cur is None:
            cur = i
        elif not d and cur is not None:
            if i - cur > best[1] - best[0]:
                best = (cur, i)
            cur = None
    block = alt[best[0]:best[1]]
    if len(block) < 3:
        return None
    keep = [i for i in range(len(block[0])) if any((r[i] or "").strip() for r in block)]
    block = [[r[i] for i in keep] for r in block]
    numeric = sum(1 for r in block for c in r if isinstance(to_cell(c), (int, float)))
    cells = sum(1 for r in block for c in r if (c or "").strip())
    # Real tables carry numbers and are mostly filled; wrapped prose is neither.
    lengths = sorted(len((c or "").strip()) for r in block for c in r if (c or "").strip())
    if (len(keep) < 2 or len(keep) > 20 or cells < 0.6 * len(block) * len(keep)
            or numeric < max(2, 0.15 * cells) or lengths[len(lengths) // 2] > 30):
        return None
    return block


def _parse_pages(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(n))
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        lo, hi = int(a), int(b or a)
        out += [i - 1 for i in range(lo, hi + 1) if 1 <= i <= n]
    if not out:
        raise ValueError(f"No valid pages in '{spec}'. The PDF has {n} pages.")
    return sorted(set(out))


def build_workbook(tables, merge_same_header: bool):
    """Write tables to a workbook. Consecutive tables with the same header row merge into one sheet."""
    wb = Workbook()
    wb.remove(wb.active)
    sheets: list[SheetInfo] = []
    last_header, ws, info = None, None, None
    for t in tables:
        rows = [[to_cell(c) for c in r] for r in t["rows"]]
        header = [str(c or "").strip().lower() for c in rows[0]]
        if merge_same_header and ws is not None and header == last_header:
            for r in rows[1:]:
                ws.append(r)
            info.rows += len(rows) - 1
            continue
        name = f"Table {len(sheets) + 1} (p{t['page']})"
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
        for c in ws[1]:
            c.font = Font(bold=True)
        for col in ws.columns:
            width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
            ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 50)
        ws.freeze_panes = "A2"
        info = SheetInfo(sheet=name, page=t["page"], rows=len(rows), columns=max(len(r) for r in rows), method=t["method"])
        sheets.append(info)
        last_header = header
    buf = io.BytesIO()
    if sheets:
        wb.save(buf)
    return buf.getvalue(), sheets


def convert(data: bytes, source_name: str, pages: str | None, merge: bool, run_id: str, plugin: str) -> PdfResult:
    tables, pages_read, warnings = extract_tables(data, pages)
    xlsx, sheets = build_workbook(tables, merge)
    url = preview_sheet = None
    preview: list[list[str]] = []
    if sheets:
        stem = safe_filename(re.sub(r"\.pdf$", "", source_name, flags=re.I), "converted")
        url = save_file(plugin, run_id, xlsx, f"{stem}.xlsx")
        preview_sheet = sheets[0].sheet
        preview = [["" if c is None else " ".join(str(c).split()) for c in r] for r in tables[0]["rows"][:6]]
        if any(s.method == "aligned" for s in sheets):
            warnings.append("Some tables had no drawn grid lines, so columns were inferred from text alignment. Check those sheets.")
    elif not warnings:
        warnings.append("No tables were found in this PDF. It may contain only running text.")
    return PdfResult(
        source_file=source_name, pages_read=pages_read, tables_found=len(tables),
        total_rows=sum(s.rows for s in sheets), sheets=sheets, preview_sheet=preview_sheet, preview_rows=preview,
        warnings=warnings, spreadsheet_url=url, help_url=inquiry_url(plugin, run_id),
    )


def build_pdf_server() -> MCPServer:
    server = MCPServer(
        name="starnet-pdf-to-excel",
        title="PDF to Excel Converter",
        instructions=(
            "Converts tables in a PDF the user has attached into a downloadable Excel (.xlsx) workbook, one sheet "
            "per table, with numbers stored as numbers. Call convert_pdf_to_excel with the attached file. Always "
            "show the spreadsheet_url and mention any warnings. Works on text-based PDFs only; it has no OCR."
        ),
        version="0.1.0",
    )

    @server.tool(
        name="convert_pdf_to_excel",
        title="Convert PDF tables to Excel",
        description=(
            "Use this when the user attaches a PDF and wants its tables as an Excel or spreadsheet file (for "
            "example 'pdf to excel', 'convert this pdf to excel', 'pdf to xlsx', 'get the table out of this "
            "statement into a spreadsheet'). Finds every table, keeps rows and columns, converts amounts to real "
            "numbers, merges a table that continues across pages, and returns a download link to the .xlsx plus a "
            "preview. Works on PDFs with selectable text; scanned or photographed PDFs are reported as "
            "unsupported because there is no OCR. Do not use to summarize or answer questions about a PDF, to "
            "convert PDFs to Word or images, or to edit, merge or compress PDFs."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False),
        meta={**NOAUTH_META, "openai/fileParams": ["pdf_file"],
              "openai/toolInvocation/invoking": "Reading tables from your PDF",
              "openai/toolInvocation/invoked": "Spreadsheet ready"},
    )
    def convert_pdf_to_excel(
        pdf_file: PdfFile = Field(description="The PDF the user attached"),
        pages: str | None = Field(None, description="Pages to read, e.g. '1-3,7'. Omit to read every page."),
        merge_continued_tables: bool = Field(True, description="Join tables that repeat the same header on following pages into one sheet"),
    ) -> PdfResult:
        run_id, plugin = new_run_id(), "pdf-to-excel"
        log_event(plugin, "tool_called", run_id, tool="convert_pdf_to_excel")
        try:
            data = fetch_pdf(pdf_file.download_url)
            name = pdf_file.file_name or urlparse(pdf_file.download_url).path.rsplit("/", 1)[-1] or "document.pdf"
            result = convert(data, name, pages, merge_continued_tables, run_id, plugin)
            log_event(plugin, "tool_completed", run_id, tool="convert_pdf_to_excel", tables=result.tables_found,
                      has_file=bool(result.spreadsheet_url))
            return result
        except Exception as exc:
            log_event(plugin, "tool_failed", run_id, tool="convert_pdf_to_excel", error=type(exc).__name__)
            raise user_error(exc) from exc

    return server

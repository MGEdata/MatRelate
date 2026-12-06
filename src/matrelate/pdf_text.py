"""Parse searchable PDFs into text and Markdown tables without rendering or OCR."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory


class PDFParseError(ValueError):
    """Safe, actionable document parsing errors that may be shown in the UI."""


class ParsedPDFText(str):
    def __new__(cls, value, metadata, table_spans):
        result = super().__new__(cls, value)
        result.parse_metadata = metadata
        result.table_spans = table_spans
        return result


def _table_markdown(matrix):
    if not matrix:
        return ''
    width = max(len(row) for row in matrix)
    if width < 2:
        return ''
    rows = []
    for row in matrix:
        cells = []
        for value in list(row) + [None] * (width - len(row)):
            value = re.sub(r'\s*\n\s*', '<br>', str(value or '').strip())
            cells.append(value.replace('|', r'\|'))
        rows.append('| ' + ' | '.join(cells) + ' |')
    rows.insert(1, '| ' + ' | '.join(['---'] * width) + ' |')
    return '\n'.join(rows)


def parse_pdf_text(file_path, max_pages=None):
    import fitz
    import pdfplumber

    if max_pages is not None and (not isinstance(max_pages, int) or max_pages < 1):
        raise PDFParseError('The PDF page limit must be a positive integer.')
    source = Path(file_path)
    table_document = None
    try:
        document = fitz.open(source)
    except Exception as exc:
        raise PDFParseError('Unable to open this PDF. Upload a valid, readable PDF file.') from exc
    try:
        if not document.is_pdf:
            raise PDFParseError('The uploaded file is not a valid PDF.')
        if document.needs_pass:
            raise PDFParseError('This PDF is password-protected. Upload an unlocked PDF.')
        total = len(document)
        limit = total if max_pages is None else min(total, max_pages)
        if not limit:
            raise PDFParseError('This PDF has no pages.')
        chunks, spans, warnings, empty_pages = [], [], [], []
        table_count, offset, characters = 0, 0, 0
        try:
            table_document = pdfplumber.open(source)
        except Exception:
            warnings.append('PDF table structure could not be recovered; native page text was retained.')

        def append(text, table=False):
            nonlocal offset
            if chunks:
                offset += 2
            if table:
                spans.append((offset, offset + len(text)))
            chunks.append(text)
            offset += len(text)

        for index in range(limit):
            page = document.load_page(index)
            blocks = [block for block in page.get_text('blocks', sort=True) if len(block) > 6 and block[6] == 0 and str(block[4]).strip()]
            detected = []
            try:
                # pdfplumber uses PDF text/vector objects, with no raster header-color analysis.
                tables = table_document.pages[index].find_tables() if table_document else []
                for table in tables:
                    markdown = _table_markdown(table.extract())
                    if markdown:
                        detected.append((fitz.Rect(table.bbox), markdown))
            except Exception:
                warnings.append(f'Page {index + 1}: table structure could not be recovered; native page text was retained.')
            finally:
                if table_document:
                    table_document.pages[index].close()
            entries = []
            for block in blocks:
                box = fitz.Rect(block[:4])
                # Avoid repeating table cells as body text. Keep any block that also contains outside text.
                if any((bbox + (-1, -1, 1, 1)).contains(box) for bbox, _ in detected):
                    continue
                entries.append((box.y0, box.x0, str(block[4]).strip(), False))
            for bbox, markdown in detected:
                table_count += 1
                entries.append((bbox.y0, bbox.x0, f'### Table {table_count} (page {index + 1})\n\n{markdown}', True))
            append(f'## Page {index + 1}')
            if not entries:
                empty_pages.append(index + 1)
                append('[No extractable text on this page.]')
            for _, _, text, is_table in sorted(entries, key=lambda item: (item[0], item[1])):
                characters += len(text)
                append(text, table=is_table)
        if not characters:
            raise PDFParseError('No extractable text was found in this PDF. Upload a searchable PDF or pre-parsed Markdown. PDF image extraction is disabled.')
        if empty_pages:
            warnings.append('No text was found on pages ' + ', '.join(map(str, empty_pages)) + '; image content on those pages was not read.')
        if limit < total:
            warnings.append(f'Only {limit} of {total} pages were parsed because an explicit page limit was set.')
        metadata = {'parser': 'PyMuPDF + pdfplumber', 'input_mode': 'parsed_text', 'total_pages': total,
                    'parsed_pages': limit, 'table_count': table_count, 'empty_pages': empty_pages,
                    'truncated': limit < total, 'warnings': warnings}
        return ParsedPDFText('\n\n'.join(chunks), metadata, spans)
    finally:
        if table_document:
            table_document.close()
        document.close()


def export_pdf(file_path, output_dir, *, max_pages=None) -> Path:
    """Save parsed PDF text, tables, and embedded images in a document folder."""
    import pymupdf

    source = Path(file_path)
    root = Path(output_dir).resolve()
    destination = root / source.stem
    if destination.exists():
        raise FileExistsError(f"PDF output already exists: {destination}")

    parsed = parse_pdf_text(source, max_pages=max_pages)
    root.mkdir(parents=True, exist_ok=True)
    markdown_name = source.with_suffix(".md").name
    with TemporaryDirectory(dir=root, prefix=".pdf-export-") as temporary:
        staged = Path(temporary) / "document"
        staged.mkdir()
        images = staged / "images"
        image_sections = []
        with pymupdf.open(source) as document:
            for page_number in range(1, parsed.parse_metadata["parsed_pages"] + 1):
                page = document.load_page(page_number - 1)
                blocks = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]
                links = []
                for block in blocks:
                    if block["type"] != 1 or not block.get("image"):
                        continue
                    index = len(links) + 1
                    filename = f"page-{page_number:03d}-image-{index:03d}.{block['ext']}"
                    images.mkdir(exist_ok=True)
                    (images / filename).write_bytes(block["image"])
                    links.append(f"![Page {page_number}, image {index}](images/{filename})")
                if links:
                    image_sections.append(f"### Page {page_number}\n\n" + "\n\n".join(links))

        markdown = str(parsed)
        if image_sections:
            markdown += "\n\n## Embedded images\n\n" + "\n\n".join(image_sections)
        (staged / markdown_name).write_text(markdown + "\n", encoding="utf-8")
        staged.rename(destination)
    return destination / markdown_name

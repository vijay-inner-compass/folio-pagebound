"""Draw one physical page of a kept original, so that a reader can check a result.

Covers FR-010, FR-013 and FR-054.
Adapted from the reference project. Changed: a page that does not exist is refused, and the picture is made in memory only.
"""
import io
import threading

from .. import paths

_drawing = threading.Lock()  # the PDF library cannot draw from two threads at once
SCALE = 2  # 144 dots to the inch: small footnotes can be read


def page_image(file_id: str, page: int) -> bytes:
    """Return one page as a PNG picture. Pages are counted from 1.

    Raises FileNotFoundError if the original is not kept any more, and ValueError if there is no such page.
    """
    import pypdfium2  # imported here, so that the page opens at once
    path = paths.LIVE / "originals" / f"{file_id}.pdf"
    if not path.exists():
        raise FileNotFoundError(path.name)
    with _drawing:
        document = pypdfium2.PdfDocument(path)
        try:
            if not 1 <= page <= len(document):
                raise ValueError(f"There is no page {page}")
            picture = document[page - 1].render(scale=SCALE).to_pil()
        finally:
            document.close()
    saved = io.BytesIO()
    picture.save(saved, "PNG")
    return saved.getvalue()

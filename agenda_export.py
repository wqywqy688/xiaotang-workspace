"""Offline PNG and portrait PDF publication. All targets pass the same safety gate."""
from io import BytesIO

from agenda_layout import paginate, WIDTH, PDF_HEIGHT
from agenda_render import render
import safe_files


def filename(snapshot, extension):
    first, last = snapshot.days[0].day, snapshot.days[-1].day
    span = str(first) if first == last else f"{first}_至_{last}"
    return f"小棠随身日程_{span}{extension}"


def targets(c, path, pages, pdf=False):
    """Validate the entire batch before asking about replacements or writing anything."""
    first = safe_files.destination(c, path, ".pdf" if pdf else ".png")
    if pdf or len(pages) == 1:
        return (first,)
    base = first.path
    return tuple(safe_files.destination(
        c, base.with_name(f"{base.stem}_{i:03d}_{page.day}.png"), ".png")
        for i, page in enumerate(pages, 1))


def _write_pdf(path, snapshot, pages, tick):
    # Raster pages preserve system Chinese fonts without redistributing font files.
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import ImageReader
    width, height = WIDTH / 3, PDF_HEIGHT / 3
    doc = Canvas(str(path), pagesize=(width, height), pageCompression=1)
    doc.setTitle("小棠随身日程")
    doc.setAuthor("小棠")
    for i,page in enumerate(pages,1):
        tick(i,len(pages))
        with render(page, snapshot, pdf=True, count=len(pages)) as pic, BytesIO() as stream:
            pic.save(stream, "JPEG", quality=94, subsampling=0)
            stream.seek(0)
            reader = ImageReader(stream)
            try:
                doc.drawImage(reader,0,0,width,height)
            finally:
                # ReportLab binds the JPEG callback to its own reader. Break
                # that cycle now so a decoded page can be freed between dates.
                reader.jpeg_fh = None
                del reader
            doc.showPage()
    doc.save()


def save_pdf(c, target, snapshot, tick=lambda i,n:None):
    pages = paginate(snapshot, "pdf")
    safe_files.publish(c, target.path, ".pdf",
                       lambda path: _write_pdf(path, snapshot, pages, tick), approved=target)
    return len(pages)


def save_png(c, batch, snapshot, pages, tick=lambda i,n:None):
    if len(batch) != len(pages):
        raise ValueError("预览页数已变化，请重新选择位置")
    for i,(target,page) in enumerate(zip(batch,pages),1):
        tick(i,len(pages))
        def write(path):
            with render(page, snapshot, count=len(pages)) as pic:
                pic.save(path, "PNG", compress_level=3)
        try:
            safe_files.publish(c, target.path, ".png", write, approved=target)
        except (OSError, ValueError, MemoryError) as exc:
            if len(batch) == 1:
                raise
            raise ValueError(f"共 {len(batch)} 张，前 {i-1} 张已保存。第 {i} 张失败，后续未写入。"
                             f"\n{target.path.name}\n{safe_files.FAILED}") from exc
    return len(batch)


def clipboard_data(image):
    with BytesIO() as stream:
        image.save(stream, "BMP")
        dib = stream.getvalue()[14:]  # CF_DIB excludes BITMAPFILEHEADER.
    with BytesIO() as stream:
        image.save(stream, "PNG", compress_level=2)
        return dib, stream.getvalue()

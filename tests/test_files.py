from io import BytesIO
from unittest.mock import patch

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest

from job_detector.ingestion.files import MAX_BYTES, InputError, clean, pdf_text, screenshot


@pytest.mark.parametrize("name,data", [("bad.jpg",b"hello"),("bad.png",b""),
                                        ("big.png",b"x"*(MAX_BYTES+1))], ids=["bad", "empty", "big"])
def test_bad_image(name, data):
    with pytest.raises(InputError):
        screenshot(name, data)


def test_mismatched_image_and_pixel_limit():
    buffer = BytesIO()
    Image.new("RGB",(32,32)).save(buffer, format="PNG")
    with pytest.raises(InputError):
        screenshot("fake.jpg",buffer.getvalue())
    with patch("job_detector.ingestion.files.MAX_PIXELS", 100):
        with pytest.raises(InputError):
            screenshot("large.png",buffer.getvalue())


def pdf(pages=1, encrypted=False, readable=False):
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(300,300)
        if readable:
            font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),
                                     NameObject("/Subtype"):NameObject("/Type1"),
                                     NameObject("/BaseFont"):NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
            stream = DecodedStreamObject()
            stream.set_data(b"BT /F1 12 Tf 20 100 Td (Python developer) Tj ET")
            page.replace_contents(stream)
    if encrypted:
        writer.encrypt("fictional")
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf_extraction():
    assert pdf_text("cv.PDF", pdf(readable=True)) == "Python developer"


@pytest.mark.parametrize("case", ["invalid", "corrupt", "encrypted", "blank", "many"])
def test_reject_pdf(case):
    data = {"invalid":b"hello","corrupt":b"%PDF-1.4"}.get(case)
    if data is None:
        data = pdf(9 if case=="many" else 1, case=="encrypted")
    with pytest.raises(InputError):
        pdf_text("cv.pdf",data)


def test_text_limits():
    for value in ["a"*51, "unsupported\x00text", "?!"]:
        with pytest.raises(InputError):
            clean(value,50)

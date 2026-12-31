from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import handbook


def sample_pdf(text):
    """Small valid release fixture with title, flowing body text and a real xref."""
    stream = f"BT /F1 24 Tf 42 750 Td (Montage) Tj 0 -45 Td /F1 11 Tf ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = b"%PDF-1.4\n"
    xref = b"0000000000 65535 f \n"
    for i, obj in enumerate(objects, 1):
        xref += b"%010d 00000 n \n" % len(pdf)
        pdf += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    return (pdf + b"xref\n0 6\n" + xref +
            b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(pdf))


class ArticleTests(unittest.TestCase):
    def setUp(self):
        self.mod = dict(name="FS25_Neu", title="Neu", repo="https://github.com/r3d42-git/FS25_Neu")

    def test_input_is_text_not_markup(self):
        node = ET.fromstring('<text><a href="javascript:alert(1)">&lt;img src=x&gt;</a></text>')
        self.assertEqual(handbook.span(node, self.mod)[1], "&lt;img src=x&gt;")

    def test_inline_text_and_table(self):
        page = ET.fromstring("""<page height="842">
          <text left="40" width="50" top="80" font="t"><b>Modell</b></text>
          <text left="160" width="50" top="81" font="t"><b>Preis</b></text>
          <text left="40" width="60" top="100" font="t">TK 20</text>
          <text left="160" width="60" top="100" font="t">32.900 €</text>
          <text left="40" width="40" top="140" font="t">Farbe</text>
          <text left="80" width="60" top="140" font="t"><b>Blau</b></text>
          <text left="140" width="5" top="141" font="t">.</text>
        </page>""")
        html = handbook.content(handbook.lines(page, {"t": 11}, self.mod), "Shop")
        self.assertIn('<td data-label="Preis">32.900 €</td>', html)
        self.assertIn("<p>Farbe <b>Blau</b>.</p>", html)

    def test_no_silent_empty_article(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                handbook.chapters(ET.fromstring("<pdf2xml/>"), self.mod, Path(tmp), Path(tmp))

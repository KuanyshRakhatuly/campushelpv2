"""python-docx көмекші функциялары: үлгі есептің рәсімделуін қайталайды."""
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
W = 16.5  # мәтін ені, см (сол 3, оң 1,5)
BODY = 14


def _fonts(el, name=FONT):
    rpr = el.get_or_add_rPr() if hasattr(el, "get_or_add_rPr") else el
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)


def _shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _borders(cell, color="c9c9c9", left=None):
    tcpr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        if left and side == "left":
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "24")
            e.set(qn("w:color"), left)
        elif left:
            e.set(qn("w:val"), "nil")
        else:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), color)
        b.append(e)
    tcpr.append(b)


class Report:
    def __init__(self):
        self.doc = Document()
        self.tables = 0
        self.figures = 0
        self.headings = []  # (level, text) — мазмұн үшін
        self.toc_pages = {}
        d = self.doc
        s = d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(3), Cm(1.5), Cm(2), Cm(2)
        st = d.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(BODY)
        st.font.color.rgb = BLACK
        _fonts(st.element)
        pf = st.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        for name, before, after in (("Heading 1", 0, 12), ("Heading 2", 12, 6), ("Heading 3", 6, 6)):
            h = d.styles[name]
            h.font.name = FONT
            h.font.size = Pt(BODY)
            h.font.bold = True
            h.font.italic = False
            h.font.color.rgb = BLACK
            _fonts(h.element)
            h.paragraph_format.space_before = Pt(before)
            h.paragraph_format.space_after = Pt(after)
            h.paragraph_format.keep_with_next = True
            h.paragraph_format.line_spacing = 1.0
            if name == "Heading 1":
                h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
                h.paragraph_format.first_line_indent = Cm(1.25)
        # Word ашылғанда өрістерді жаңарту (беттер нөмірі)
        settings = d.settings.element
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings.append(uf)
        for rf in d.styles.element.iter(qn("w:rFonts")):
            for a in list(rf.attrib):
                if "Theme" in a or "theme" in a:
                    del rf.attrib[a]
            for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rf.set(qn(a), FONT)

    # ---------- мәтін ----------
    def _runs(self, p, text, size=None, color=None, italic=False):
        """**қалың**, *көлбеу*, [[ТОЛТЫРУ: ...]] — сары түспен белгіленген толтыратын жер."""
        for a, b in (("✅", "✓"), ("❌", "✗"), ("🟡", "◐"), ("⛔", "○"), ("🟢", "●"), ("⚠️", "(!)")):
            text = text.replace(a, b)
        parts = re.split(r"(\*\*.+?\*\*|\[\[.+?\]\]|`.+?`)", text)
        for part in parts:
            if not part:
                continue
            if part.startswith("**"):
                r = p.add_run(part[2:-2])
                r.bold = True
            elif part.startswith("[["):
                r = p.add_run("[" + part[2:-2] + "]")
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
                r.bold = True
            elif part.startswith("`"):
                r = p.add_run(part[1:-1])
                r.font.name = "Consolas"
                _fonts(r._element, "Consolas")
                r.font.size = Pt((size or BODY) - 2)
            else:
                r = p.add_run(part)
            if size and not part.startswith("`"):
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color
            if italic:
                r.italic = True
        return p

    def p(self, text, align="justify", size=None, bold=False, italic=False, after=0, indent=True):
        par = self.doc.add_paragraph()
        par.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT, "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
        par.paragraph_format.space_after = Pt(after)
        if indent and align == "justify":
            par.paragraph_format.first_line_indent = Cm(1.25)
        if bold:
            text = f"**{text}**"
        self._runs(par, text, size=size, italic=italic)
        return par

    def bullets(self, items, numbered=False):
        for i, it in enumerate(items, 1):
            par = self.doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            par.paragraph_format.first_line_indent = Cm(1.25)
            self._runs(par, (f"{i}) " if numbered else "– ") + it)

    def h1(self, text, new_page=True, toc=True):
        if new_page:
            self.page_break()
        text = text.upper()
        if toc:
            self.headings.append((1, text))
        return self.doc.add_heading(text, level=1)

    def h2(self, text):
        self.headings.append((2, text))
        return self.doc.add_heading(text, level=2)

    def h3(self, text):
        self.headings.append((3, text))
        return self.doc.add_heading(text, level=3)

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---------- кесте ----------
    def table(self, caption, header, rows, widths=None, size=12, note=None):
        self.tables += 1
        cap = self.doc.add_paragraph()
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.space_after = Pt(0)
        cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        self._runs(cap, f"{self.tables}-кесте – {caption}")
        t = self.doc.add_table(rows=1, cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        total = W
        widths = widths or [total / len(header)] * len(header)
        k = total / sum(widths)
        widths = [w * k for w in widths]
        # LibreOffice берёт ширины из tblGrid, Word — из tcW; задаём оба.
        for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(int(Cm(w).twips)))
        tblPr = t._tbl.tblPr
        tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(int(Cm(total).twips))); tw.set(qn("w:type"), "dxa")
        for old in tblPr.findall(qn("w:tblW")) + tblPr.findall(qn("w:tblLayout")):
            tblPr.remove(old)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed")
        # порядок по схеме: tblStyle … tblW, jc, … tblLayout, tblCellMar, tblLook
        order = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize", "tblW", "jc",
                 "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook"]
        kids = list(tblPr) + [tw, lay]
        for c in list(tblPr):
            tblPr.remove(c)
        kids.sort(key=lambda e: order.index(e.tag.split('}')[1]) if e.tag.split('}')[1] in order else 99)
        for c in kids:
            tblPr.append(c)
        for i, h in enumerate(header):
            c = t.rows[0].cells[i]
            c.width = Cm(widths[i])
            _borders(c, color="000000")
            par = c.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.first_line_indent = Cm(0)
            self._runs(par, f"**{h}**", size=size)
        tr = t.rows[0]._tr
        trpr = tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trpr.append(th)
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                c = cells[i]
                c.width = Cm(widths[i])
                _borders(c, color="000000")
                lines = str(val).split("\n")
                for j, line in enumerate(lines):
                    par = c.paragraphs[0] if j == 0 else c.add_paragraph()
                    par.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    par.paragraph_format.first_line_indent = Cm(0)
                    self._runs(par, line, size=size)
        after = self.doc.add_paragraph()
        after.paragraph_format.space_after = Pt(6)
        if note:
            after.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            self._runs(after, "Ескерту – " + note, size=12)
        return t

    def callout(self, title, text):
        """Курстық жұмыста рамка мен түс жоқ: қалың жетекші сөзі бар қарапайым абзац."""
        return self.p(f"**{title}** {text}")

    def todo(self, text):
        """Студент өзі толтыратын блок (сары)."""
        t = self.doc.add_table(rows=1, cols=1)
        c = t.rows[0].cells[0]
        c.width = Cm(17)
        _shade(c, "fff3c4")
        _borders(c, left="d68910")
        par = c.paragraphs[0]
        par.paragraph_format.space_after = Pt(2)
        self._runs(par, f"**ТОЛТЫРУ КЕРЕК (студент).** {text}", size=11)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # ---------- сурет ----------
    def figure(self, path, caption, width=15):
        self.figures += 1
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.paragraph_format.space_before = Pt(6)
        par.paragraph_format.first_line_indent = Cm(0)
        par.add_run().add_picture(str(path), width=Cm(min(width, W)))
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.first_line_indent = Cm(0)
        cap.paragraph_format.space_before = Pt(4)
        cap.paragraph_format.space_after = Pt(10)
        self._runs(cap, f"{self.figures}-сурет – {caption}")

    def figure_placeholder(self, caption, what):
        self.figures += 1
        t = self.doc.add_table(rows=1, cols=1)
        c = t.rows[0].cells[0]
        c.width = Cm(17)
        _shade(c, "fff3c4")
        _borders(c, color="d68910")
        par = c.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_before = Pt(18)
        par.paragraph_format.space_after = Pt(18)
        self._runs(par, f"[[СКРИНШОТ ҚОЮ: {what}]]", size=11)
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(10)
        self._runs(cap, f"{self.figures}-сурет – {caption}", size=11, italic=True)

    # ---------- мазмұн, нөмірлер ----------
    def toc(self, pages=None):
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._runs(par, "**МАЗМҰНЫ**")
        par.paragraph_format.space_after = Pt(12)
        self.toc_anchor = par
        return par

    def fill_toc(self, pages):
        """Мазмұнды тақырыптардан статикалық түрде жасайды (беттер — LibreOffice рендерінен)."""
        anchor = self.toc_anchor
        prev = anchor
        for lvl, text in self.headings:
            new = OxmlElement("w:p")
            prev._p.addnext(new)
            from docx.text.paragraph import Paragraph

            par = Paragraph(new, anchor._parent)
            pf = par.paragraph_format
            pf.space_after = Pt(0)
            pf.left_indent = Cm({1: 0, 2: 0.5, 3: 1.0}[lvl])
            pf.first_line_indent = Cm(0)
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.tab_stops.add_tab_stop(Cm(W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            r = par.add_run(f"{text}\t{pages.get(text, '')}")
            r.font.size = Pt(BODY)
            prev = par

    def page_numbers(self):
        s = self.doc.sections[0]
        s.different_first_page_header_footer = True
        par = s.footer.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = par.add_run()
        for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if kind:
                f = OxmlElement("w:fldChar")
                f.set(qn("w:fldCharType"), kind)
                r._r.append(f)
            else:
                it = OxmlElement("w:instrText")
                it.set(qn("xml:space"), "preserve")
                it.text = txt
                r._r.append(it)

    def save(self, path, tokens=None):
        for par in self.doc.paragraphs:
            for r in par.runs:
                for k, v in (tokens or {}).items():
                    if k in r.text:
                        r.text = r.text.replace(k, str(v))
        self.doc.save(path)

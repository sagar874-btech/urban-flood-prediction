import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import content as K
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = Path(__file__).parent; FIG = HERE / "figures"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
CITE = re.compile(r"\[\[([a-z0-9,]+)\]\]")
# ---- citation numbering by first appearance (abstract has no citations)
order = []
def scan(t):
    for m in CITE.findall(t):
        for k in m.split(","):
            if k not in order: order.append(k)
for b in K.C:
    if b[0] in ("p", "h1", "h2"): scan(b[1])
    elif b[0] == "fig": scan(b[2])
assert set(order) == set(K.REFS), (set(K.REFS) ^ set(order))
num = {k: i + 1 for i, k in enumerate(order)}
cite_docx = lambda t: CITE.sub(lambda m: ", ".join(f"[{num[k]}]" for k in m.group(1).split(",")), t)

import subprocess, tempfile, copy
from docx import Document as _D
def omml(latex):
    """LaTeX -> OMML element via pandoc (native, editable Word equation)."""
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "e.md"; dst = Path(d) / "e.docx"; src.write_text("$$" + latex + "$$\n", encoding="utf-8")
        subprocess.run(["pandoc", str(src), "-o", str(dst)], check=True)
        m = _D(str(dst)).element.body.find(".//" + qn("m:oMath"))
        assert m is not None, "pandoc produced no OMML for: " + latex[:40]
        return copy.deepcopy(m)

import shutil
def eq_image(latex, n):
    """Render an equation with real LaTeX (Times-compatible math) -> tightly cropped 400-dpi PNG; returns (path, natural width in inches)."""
    from PIL import Image, ImageChops
    d = HERE / "_eq"; d.mkdir(exist_ok=True); stem = d / f"eq{n}"
    stem.with_suffix(".tex").write_text("\\documentclass[10pt]{article}\\usepackage{mathptmx,amsmath,amssymb}\\pagestyle{empty}\\begin{document}\\begin{equation*}" + latex + "\\end{equation*}\\end{document}")
    subprocess.run(["pdflatex", "-interaction=batchmode", "-output-directory", str(d), str(stem.with_suffix(".tex"))], check=True, capture_output=True)
    subprocess.run(["pdftocairo", "-png", "-r", "400", "-singlefile", str(stem.with_suffix(".pdf")), str(stem)], check=True)
    im = Image.open(str(stem) + ".png").convert("RGB"); bbox = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    im = im.crop((bbox[0] - 6, bbox[1] - 6, bbox[2] + 6, bbox[3] + 6)); im.save(str(stem) + ".png", dpi=(400, 400))
    return Path(str(stem) + ".png"), im.size[0] / 400

# ================= DOCX =================
doc = Document()
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(10); st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(0); st.paragraph_format.space_before = Pt(0); st.paragraph_format.line_spacing = 1.0
s0 = doc.sections[0]; s0.page_width, s0.page_height = Inches(8.5), Inches(11)
s0.top_margin, s0.bottom_margin, s0.left_margin, s0.right_margin = Inches(0.75), Inches(0.9), Inches(0.625), Inches(0.625)

def runs(par, text, size=None, bold=None, italic=None, font=None, caps=False):
    for tok in re.split(r"(</?(?:i|b|c|sub)>)", text):
        if tok in ("<i>", "<b>", "<c>", "<sub>"): runs.state.add(tok); continue
        if tok in ("</i>", "</b>", "</c>", "</sub>"): runs.state.discard("<" + tok[2:]); continue
        if not tok: continue
        r = par.add_run(tok)
        if size: r.font.size = Pt(size)
        r.bold = bold or ("<b>" in runs.state) or None; r.italic = italic or ("<i>" in runs.state) or None
        if "<c>" in runs.state: r.font.name = "Courier New"; r.font.size = Pt((size or 10) - 1)
        if "<sub>" in runs.state: r.font.subscript = True
        if font: r.font.name = font
        if caps: r.font.small_caps = True
runs.state = set()
def para(text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=10, indent=True, **kw):
    p = doc.add_paragraph(); p.alignment = align
    if indent: p.paragraph_format.first_line_indent = Inches(0.2)
    runs(p, cite_docx(text), size=size, **kw); return p
def cols(section, n, space=360):
    sp = section._sectPr; c = sp.find(qn("w:cols"))
    if c is None: c = OxmlElement("w:cols"); sp.append(c)
    c.set(qn("w:num"), str(n)); c.set(qn("w:space"), str(space))

# title block (single column)
p = para(K.TITLE, WD_ALIGN_PARAGRAPH.CENTER, 20, indent=False, bold=True); p.paragraph_format.space_after = Pt(10)
g = para(K.GUIDE, WD_ALIGN_PARAGRAPH.CENTER, 10, indent=False, italic=True); g.paragraph_format.space_before = Pt(2); g.paragraph_format.space_after = Pt(8)
t = doc.add_table(rows=1, cols=len(K.AUTHOR_BLOCKS)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
for i, ab in enumerate(K.AUTHOR_BLOCKS):
    t.columns[i].width = Inches(3.6); cell = t.cell(0, i); cell.width = Inches(3.6)
    q = cell.paragraphs[0]; q.alignment = WD_ALIGN_PARAGRAPH.CENTER; runs(q, ab["name"], size=11, bold=True)
    for j, line in enumerate(ab["lines"]):
        q = cell.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER; runs(q, line, size=9.5, italic=(j >= 1))
gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(6); gap.add_run(' ').font.size = Pt(6)
body = doc.add_section(WD_SECTION.CONTINUOUS); cols(body, 2, 360)

p = para("", size=9, indent=False); p.paragraph_format.space_after = Pt(4)
runs(p, "Abstract—", size=9, bold=True, italic=True); runs(p, K.ABSTRACT, size=9, bold=True)
p = para("", size=9, indent=False); p.paragraph_format.space_after = Pt(8)
runs(p, "Index Terms—", size=9, bold=True, italic=True); runs(p, K.KEYWORDS, size=9, bold=True, italic=False)

def border(cell, **kw):
    tcPr = cell._tc.get_or_add_tcPr(); b = tcPr.find(qn("w:tcBorders"))
    if b is None: b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for edge, val in kw.items():
        e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), val); e.set(qn("w:sz"), "6"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000"); b.append(e)
h1n = fig_n = tab_n = eq_n = 0
for b in K.C:
    k = b[0]
    if k == "h1":
        p = para(f"{ROMAN[h1n]}. {b[1].upper()}", WD_ALIGN_PARAGRAPH.CENTER, 10, indent=False); h1n += 1
        p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(4); p.paragraph_format.keep_with_next = True
    elif k == "h2":
        sub = sum(1 for x in K.C[:K.C.index(b)] if x[0] == "h2" and K.C.index(x) > max([K.C.index(y) for y in K.C[:K.C.index(b)] if y[0] == "h1"]))
        p = para(f"{chr(65 + sub)}. {b[1]}", WD_ALIGN_PARAGRAPH.LEFT, 10, indent=False, italic=True)
        p.paragraph_format.space_before = Pt(5); p.paragraph_format.space_after = Pt(2); p.paragraph_format.keep_with_next = True
    elif k == "p": para(b[1])
    elif k == "eq":
        eq_n += 1; p = para("", WD_ALIGN_PARAGRAPH.LEFT, 9.5, indent=False)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(3.5), WD_TAB_ALIGNMENT.RIGHT); p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(1.7), WD_TAB_ALIGNMENT.CENTER)
        img, w = eq_image(b[1], eq_n); p.add_run("\t"); p.add_run().add_picture(str(img), width=Inches(min(w, 2.95))); runs(p, f"\t({eq_n})", size=10)
    elif k == "fig":
        fig_n += 1; p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True; p.paragraph_format.space_before = Pt(4)
        p.add_run().add_picture(str(FIG / b[1]), width=Inches(3.4))
        c = para(f"Fig. {fig_n}. {b[2]}", WD_ALIGN_PARAGRAPH.CENTER, 8, indent=False); c.paragraph_format.space_after = Pt(6)
    elif k == "table":
        tab_n += 1
        p = para(f"TABLE {ROMAN[tab_n-1]}", WD_ALIGN_PARAGRAPH.CENTER, 8, indent=False); p.paragraph_format.space_before = Pt(4); p.paragraph_format.keep_with_next = True
        p = para(b[1].upper(), WD_ALIGN_PARAGRAPH.CENTER, 8, indent=False); p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
        hdr, rows, widths = b[3], b[4], b[5]
        t = doc.add_table(rows=1 + len(rows), cols=len(hdr)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
        for ci, w in enumerate(widths): t.columns[ci].width = Inches(w)
        tblPr = t._tbl.tblPr; lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None: tw = OxmlElement("w:tblW"); tblPr.append(tw)
        tw.set(qn("w:type"), "dxa"); tw.set(qn("w:w"), str(int(sum(widths) * 1440)))
        for ri, row in enumerate([hdr] + rows):
            for ci, val in enumerate(row):
                cell = t.cell(ri, ci); cell.width = Inches(widths[ci]); cp = cell.paragraphs[0]
                cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if b[2][ci] in "lL" else WD_ALIGN_PARAGRAPH.RIGHT
                runs(cp, val, size=8, bold=(ri == 0)); cp.paragraph_format.keep_with_next = ri < len(rows)
                if ri == 0: border(cell, top="single", bottom="single")
                if ri == len(rows): border(cell, bottom="single")
        sp = doc.add_paragraph(); sp.paragraph_format.space_after = Pt(4)
p = para("REFERENCES", WD_ALIGN_PARAGRAPH.CENTER, 10, indent=False); p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(4); p.paragraph_format.keep_with_next = True
for k in order:
    p = para(f"[{num[k]}]\t{K.REFS[k]}", WD_ALIGN_PARAGRAPH.JUSTIFY, 8, indent=False)
    p.paragraph_format.left_indent = Inches(0.3); p.paragraph_format.first_line_indent = Inches(-0.3); p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.tab_stops.add_tab_stop(Inches(0.3))
core = doc.core_properties; core.title = K.TITLE; core.author = ""; core.comments = "IEEE conference format"
doc.save(HERE / "FloodWatchAI_IEEE_paper.docx"); print("docx saved; figs", fig_n, "tables", tab_n, "eqs", eq_n)

# ================= LaTeX (IEEEtran) =================
UNI = {"≥": "$\\geq$", "≤": "$\\leq$", "×": "$\\times$", "σ": "$\\sigma$", "→": "$\\rightarrow$", "–": "--", "—": "---", "’": "'", "“": "``", "”": "''", "í": "\\'{\\i}", "−": "$-$", "ε": "$\\varepsilon$"}
def tex(t):
    t = CITE.sub(lambda m: "\x00" + m.group(1) + "\x01", t)
    for a, b in (("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("#", "\\#"), ("_", "\\_"), ("$", "\\$")): t = t.replace(a, b)
    t = re.sub(r"<i>(.*?)</i>", r"\\textit{\1}", t); t = re.sub(r"<b>(.*?)</b>", r"\\textbf{\1}", t)
    t = re.sub(r"<c>(.*?)</c>", r"\\texttt{\1}", t); t = re.sub(r"<sub>(.*?)</sub>", r"\\textsubscript{\1}", t)
    for a, b in UNI.items(): t = t.replace(a, b)
    return re.sub("\x00([a-z0-9,]+)\x01", r"\\cite{\1}", t)
out = [r"\documentclass[conference]{IEEEtran}", r"\usepackage{cite}", r"\usepackage{amsmath,amssymb,amsfonts}", r"\usepackage{graphicx}", r"\usepackage{textcomp}", r"\usepackage{url}", r"\usepackage{xcolor}",
       r"\begin{document}", r"\title{" + tex(K.TITLE) + r"\\[1.2ex]{\normalfont\normalsize\itshape " + tex(K.GUIDE) + "}}",
       r"\author{" + r" \and ".join(r"\IEEEauthorblockN{" + tex(ab["name"]) + r"}\IEEEauthorblockA{" + r" \\ \relax ".join(tex(l) for l in ab["lines"]) + "}" for ab in K.AUTHOR_BLOCKS) + "}",
       r"\maketitle", r"\begin{abstract}", tex(K.ABSTRACT), r"\end{abstract}", r"\begin{IEEEkeywords}", tex(K.KEYWORDS), r"\end{IEEEkeywords}"]
for b in K.C:
    k = b[0]
    if k == "h1": out.append(r"\section{" + tex(b[1]) + "}")
    elif k == "h2": out.append(r"\subsection{" + tex(b[1]) + "}")
    elif k == "p": out.append(tex(b[1]) + "\n")
    elif k == "eq": out += [r"\begin{equation}", b[1], r"\end{equation}"]
    elif k == "fig": out += [r"\begin{figure}[!t]", r"\centering", r"\includegraphics[width=\columnwidth]{figures/" + b[1] + "}", r"\caption{" + tex(b[2]) + "}", r"\end{figure}"]
    elif k == "table":
        spec = "".join(("p{%.2fin}" % b[5][i]) if c == "L" else c for i, c in enumerate(b[2]))
        out += [r"\begin{table}[!t]", r"\caption{" + tex(b[1]) + "}", r"\centering\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{" + spec + "}", r"\hline"]
        out.append(" & ".join(r"\textbf{" + tex(h) + "}" for h in b[3]) + r" \\ \hline")
        out += [" & ".join(tex(c) for c in r) + r" \\" for r in b[4]] + [r"\hline", r"\end{tabular}", r"\end{table}"]
out += [r"\begin{thebibliography}{99}"] + [r"\bibitem{" + k + "} " + tex(K.REFS[k]).replace("[Online]. Available: ", "[Online]. Available: ") for k in order] + [r"\end{thebibliography}", r"\end{document}"]
(HERE / "ieee_paper.tex").write_text("\n".join(out), encoding="utf-8"); print("tex saved")

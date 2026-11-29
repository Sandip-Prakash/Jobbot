"""Cornell-format one-page resume (Sandip_PMM_1 look): centered headings, no rules, gray descriptors, round bullets.
Usage: python3 -I build_cornell.py spec.json out.pdf"""
import json, sys
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import Paragraph, Table, TableStyle, Spacer, SimpleDocTemplate, KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from pypdf import PdfReader

F = '/usr/share/fonts/truetype/crosextra/Carlito-'
for n, f in [('C', 'Regular'), ('CB', 'Bold'), ('CI', 'Italic'), ('CBI', 'BoldItalic')]:
    pdfmetrics.registerFont(TTFont(n, F + f + '.ttf'))
pdfmetrics.registerFont(TTFont('Arial', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'))
addMapping('C', 0, 0, 'C'); addMapping('C', 1, 0, 'CB'); addMapping('C', 0, 1, 'CI'); addMapping('C', 1, 1, 'CBI')

spec = json.load(open(sys.argv[1])); out = sys.argv[2]
M = 36; FW = letter[0] - 2 * M; LEAD = 12.0; GRAY = '#9a9a9a'
body = ParagraphStyle('b', fontName='C', fontSize=10, leading=LEAD)
just = ParagraphStyle('j', parent=body, alignment=TA_JUSTIFY)
bul = ParagraphStyle('bu', parent=body, leftIndent=12, bulletIndent=1, bulletFontName='Arial', bulletFontSize=6.5)
name = ParagraphStyle('n', fontName='CB', fontSize=13, leading=15, alignment=TA_CENTER)
cont = ParagraphStyle('c', parent=body, alignment=TA_CENTER)
head = ParagraphStyle('h', fontName='CB', fontSize=11, leading=13, alignment=TA_CENTER, spaceBefore=5, spaceAfter=1)
right = ParagraphStyle('r', parent=body, alignment=TA_RIGHT)
story = []; warn = []
def e(t): return t.replace('&', '&amp;')
def P(t, s=body): return Paragraph(t, s)
def H(t): story.append(P(t, head))
def g(t): return '<font color="%s">%s</font>' % (GRAY, e(t))
def row(l, r, lw=0.74):
    t = Table([[P(l), P(r, right)]], colWidths=[FW * lw, FW * (1 - lw)])
    t.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                           ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    return t
def B(t, raw=False):
    p = Paragraph(t if raw else e(t), bul, bulletText='●'); w, h = p.wrap(FW, 999)
    n = round(h / LEAD)
    if n > 2: warn.append('>2 LINES: ' + t[:60])
    if n >= 2:
        last = p.blPara.lines[-1]
        extra = last[0] if isinstance(last, tuple) else last.extraSpace
        fill = (FW - bul.leftIndent - extra) / (FW - bul.leftIndent)
        if fill < 0.5: warn.append('SHORT %.0f%%: %s' % (fill * 100, t[:60]))
    return p
def entries(items):
    for co, desc, loc, title, dates, bl in items:
        hdr = [row('<b>%s</b> %s' % (co, g('(' + desc + ')')), '<b>%s</b>' % loc, 0.8),
               row('<b>%s</b>' % e(title), '<b>%s</b>' % dates, 0.72)]
        bs = [B(b) for b in bl]
        story.append(KeepTogether(hdr + bs[:1])); story.extend(bs[1:])
        story.append(Spacer(1, 3))

story.append(P('SANDIP PRAKASH BADRAPPAN', name))
story.append(P('Tel: (646) 419-9590 | Email: sb2774@cornell.edu | '
               '<a href="https://www.linkedin.com/in/sandipprakash/" color="#1155cc"><u>LinkedIn</u></a>', cont))
H('SUMMARY'); story.append(P(e(spec['summary']), just))
H('PROFESSIONAL EXPERIENCE'); entries(spec['jobs'])
H('ENTREPRENEURSHIP &amp; CONSULTING PROJECTS'); entries(spec['projects'])
H('EDUCATION')
story += [row('<b>CORNELL SC JOHNSON COLLEGE OF BUSINESS</b>, Master of Business Administration', '<b>New York, NY | 2026</b>'),
          P(e("GPA: 3.9/4.0; Distinction (Top 10% of class); Dean's List; Merit Scholar; VP Marketing & Events; TA for 7+ courses (~400 students)")),
          Spacer(1, 2),
          row('<b>SHIV NADAR UNIVERSITY</b>, B.S. Electrical &amp; Electronics Engineering', '<b>Noida, India | 2018</b>'),
          P('GPA: 3.67/4.0; 75% Merit Scholarship; Best Young Researcher Award; Springer-published research')]
H('LEADERSHIP &amp; INITIATIVES')
for b in spec['leadership']: story.append(B(b, raw=True))
H('ADDITIONAL')
story += [P('<b>Skills:</b> ' + e(spec['skills'])),
          P('<b>Languages:</b> English &amp; Hindi (full professional); Tamil (native); Kannada (fluent)'),
          P('<b>Interests:</b> ' + e('Theatre, screenwriting & film direction (Tata campaign film), Toastmasters (Level I), psychology & wordplay'))]
doc = SimpleDocTemplate(out, pagesize=letter, leftMargin=M - 6, rightMargin=M - 6, topMargin=24, bottomMargin=24,
                        title='Sandip Prakash Badrappan - Resume', author='Sandip Prakash Badrappan')
doc.build(story)
for w in warn: print('  ' + w)
print(out, 'pages:', len(PdfReader(out).pages))

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
def load(path): return json.loads((ROOT/path).read_text())
def document(title, intro):
 d=Document(); s=d.sections[0]; s.top_margin=Cm(1.8); s.bottom_margin=Cm(1.8); s.left_margin=Cm(2); s.right_margin=Cm(2)
 for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3']:
  st=d.styles[name]; st.font.name='DejaVu Sans'; st.font.color.rgb=RGBColor(0,0,0)
 d.styles['Normal'].font.size=Pt(10)
 d.styles['Normal'].paragraph_format.space_after=Pt(6)
 d.styles['Normal'].paragraph_format.line_spacing=1.1
 d.styles['Normal'].paragraph_format.keep_together=True
 for st in d.styles:
  for e in list(st.element.iter(qn('w:pBdr'))):e.getparent().remove(e)
 d.styles['Title'].font.size=Pt(22)
 d.styles['Heading 1'].font.size=Pt(15)
 d.styles['Heading 2'].font.size=Pt(12)
 d.add_paragraph(title,'Title'); add(d,intro)
 return d
def add(d,text):
 if not isinstance(text,str): text=json.dumps(text,ensure_ascii=False,indent=2)
 for p in text.split('\n'):
  if p.strip(): d.add_paragraph(p)
def section(d,title,text=None):
 d.add_heading(title,level=1)
 if text is not None: add(d,text)
def table(d,headers,rows):
 t=d.add_table(rows=1, cols=len(headers)); t.autofit=False
 widths=([11.5,2.75,2.75] if len(headers)==3 and headers[0]=='Критерий' else [17/len(headers)]*len(headers))
 for col,w in zip(t.columns,widths):col.width=Cm(w)
 for c,v in zip(t.rows[0].cells,headers): c.text=str(v)
 for row in rows:
  for c,v in zip(t.add_row().cells,row): c.text=str(v)
 for i,row in enumerate(t.rows):
  trPr=row._tr.get_or_add_trPr(); trPr.append(OxmlElement('w:cantSplit'))
  if i==0:trPr.append(OxmlElement('w:tblHeader'))
  if len(headers)==3 and headers[0]=='Критерий':
   for c,w in zip(row.cells,[11.5,2.75,2.75]):c.width=Cm(w)
  for c in row.cells:
   tcPr=c._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    e=OxmlElement('w:'+edge); e.set(qn('w:val'),'single'); e.set(qn('w:sz'),'4'); e.set(qn('w:color'),'D9D9D9'); borders.append(e)
   tcPr.append(borders)
   if i==0:
    sh=OxmlElement('w:shd'); sh.set(qn('w:fill'),'E8EDF2'); tcPr.append(sh)
    for p in c.paragraphs:
     for r in p.runs:r.bold=True
   if i<len(t.rows)-1:
    for p in c.paragraphs:p.paragraph_format.keep_with_next=True
 return t
def rich(d,text):
 lines=text.splitlines(); i=0
 while i<len(lines):
  line=lines[i].strip()
  if line.startswith('|') and i+1<len(lines) and '---' in lines[i+1]:
   headers=[x.strip() for x in line.strip('|').split('|')]; i+=2; rows=[]
   while i<len(lines) and lines[i].strip().startswith('|'):
    rows.append([x.strip() for x in lines[i].strip().strip('|').split('|')]); i+=1
   
   for row in rows:
    if len(row)==3 and len(headers)==3:
     p=d.add_paragraph(); p.add_run(row[0]).bold=True; p.paragraph_format.keep_with_next=True
     for h,v in zip(headers[1:],row[1:]):d.add_paragraph(h+': '+v)
    else: table(d,headers,[row])
   continue
  if line:
   import re
   line=re.sub(r'\*\*(.*?)\*\*',r'\1',line)
   line=re.sub(r'^#{1,6}\s*','',line)
   d.add_paragraph(line)
  i+=1

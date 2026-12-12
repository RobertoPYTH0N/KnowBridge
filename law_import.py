"""Local, non-generative extraction for the legislation library."""
import io, os, re, shutil, subprocess, zipfile
from pathlib import Path
import fitz
from docx import Document

MAX_BYTES=10*1024*1024
MAX_TEXT=2000000

def read_file(f):
    name=f.filename.replace('\\','/').rsplit('/',1)[-1][:200]
    raw=f.read(MAX_BYTES+1)
    if not raw or len(raw)>MAX_BYTES or Path(name).suffix.lower() not in ('.pdf','.docx','.txt'):
        raise ValueError('Choose a non-empty PDF, DOCX or UTF-8 TXT file up to 10 MB.')
    return name,raw

def extract(name,raw):
    ext=Path(name).suffix.lower(); warnings=[]
    if ext=='.txt':
        text=raw.decode('utf-8-sig')
    elif ext=='.docx':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>100*1024*1024: raise ValueError('DOCX expanded size exceeds limit.')
        doc=Document(io.BytesIO(raw))
        from docx.text.paragraph import Paragraph
        from docx.table import Table
        chunks=[]
        for el in doc.element.body:
            if el.tag.endswith('}p'): chunks.append(Paragraph(el,doc).text)
            elif el.tag.endswith('}tbl'):
                chunks.extend('\t'.join(cell.text for cell in row.cells) for row in Table(el,doc).rows)
        text='\n'.join(chunks)
        warnings.append('Verify numbering, tables, footnotes and tracked changes against the original; Word extraction may omit them.')
    else:
        parts=[]; ocr=[]; missing=[]
        with fitz.open(stream=raw,filetype='pdf') as doc:
            if doc.needs_pass: raise ValueError('Password-protected PDF is not supported.')
            if len(doc)>1000: raise ValueError('PDF exceeds 1,000 pages.')
            for i,p in enumerate(doc):
                t=p.get_text(sort=True)
                if not t.strip():
                    exe=os.getenv('KB_TESSERACT') or shutil.which('tesseract') or str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Tesseract-OCR'/'tesseract.exe')
                    if len(ocr)+len(missing)<10:
                        try:
                            scale=min(2,2400/max(p.rect.width,p.rect.height)); img=p.get_pixmap(matrix=fitz.Matrix(scale,scale)).tobytes('png')
                            t=subprocess.run([exe,'stdin','stdout','-l',os.getenv('KB_OCR_LANG','eng')],input=img,capture_output=True,check=True,timeout=12).stdout.decode('utf-8')
                            if t.strip(): ocr.append(i+1)
                        except (OSError,subprocess.SubprocessError,UnicodeError): pass
                    if not t.strip(): missing.append(i+1)
                parts.append(t)
                if sum(map(len,parts))>MAX_TEXT: raise ValueError('Extracted text exceeds 2 million characters.')
        if missing: raise ValueError('No readable text on PDF pages '+', '.join(map(str,missing[:30]))+'. Check OCR installation/language or use a searchable PDF. Import stopped to avoid missing text.')
        text='\n'.join(parts)
        warnings.append('Check reading order, footnotes, tables and article numbering against the PDF.')
        if ocr: warnings.append('OCR used on pages '+', '.join(map(str,ocr))+'. Verify every character. OCR is limited to 10 textless pages per import.')
    if not text.strip() or len(text)>MAX_TEXT: raise ValueError('No readable text, or text exceeds 2 million characters.')
    return text,warnings

def metadata(text):
    head=text[:4000]; lines=[x.strip() for x in head.splitlines() if x.strip()]
    out={}
    for line in lines[:20]:
        if re.search(r'\b(?:law|act|regulation|directive|įstatymas|lege)\b',line,re.I) and not re.match(r'(?i)article\s+\d',line) and len(line)<250:
            out['title']=line; break
    m=re.search(r'(?i)\b(?:No\.?|Nr\.?)\s*([A-ZIVX0-9]+[-/]\d+(?:/\d+)?)',head)
    if m: out['number']=m.group(1)
    if re.search(r'(?i)republic of lithuania|lietuvos respublikos',head): out['jurisdiction']='Lithuania'
    if re.search(r'(?i)\barticle\s+\d',text): out['language']='English'
    elif re.search(r'(?i)\b\d+\.?\s+straipsnis',text): out['language']='Lithuanian'
    elif re.search(r'(?i)\barticolul\s+\d',text): out['language']='Romanian'
    for kind in ('Law','Regulation','Directive','Act'):
        if re.search(r'\b'+kind+r'\b',out.get('title',''),re.I): out['kind']=kind; break
    return out

from navigation import SIDEBAR
import re, json, html, unicodedata
import law_import
import legal_rank
from flask import jsonify
from urllib.parse import urlsplit
from flask import request, session, abort, redirect, render_template_string, Response
from markupsafe import Markup

PREFIX='[[KB_LEGAL]]'
ARTICLE=re.compile(r'(?im)^\s*(?:(?:articolul|article|art\.?)[ \t]+(\d+(?:[.\-^]\d+)?[¹²³⁴⁵⁶⁷⁸⁹⁰]*)(?!\d)|(?:(\d+(?:[.\-^]\d+)?)\.?[ \t]+straipsnis)\b)')
def norm(s):
 return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
def words(s): return set(re.findall(r'\w+',norm(s)))
def sections(s):
 matches=list(ARTICLE.finditer(s)); return [(m.group(1) or m.group(2),s[m.start():matches[i+1].start() if i+1<len(matches) else len(s)]) for i,m in enumerate(matches)] or [('',s)]
QUERY_ART=re.compile(r'(?i)\b(?:articol(?:ul|ului)?|article|art\.?)\s*(\d+(?:[.\-^]\d+)?[¹²³⁴⁵⁶⁷⁸⁹⁰]*)|\b(\d+)\s*(?:straipsn\w*)')
LEGAL=re.compile(r'\b(?:law|laws|legal|legislation|statute|regulation|directive|article|articles|art\.?|act|gdpr|lege\w*|legislati\w*|articol\w*|ordonant\w*|hotarare\w*|codul|juridic\w*|istatym\w*|straipsn\w*|teises|reglament\w*|decree)\b',re.I)
STOP=set('what does say about the a an of in on for to is show me please article art law laws legal legislation regulation act article give text exact according which and or can i what are tell under provisions care ce spune din legea lege legii articolul articol art privind despre pentru si din la de in cu textul imi arata prevederi este sunt se'.split())
def register(app,db,user,log):
 with db() as c:
  c.execute('''CREATE TABLE IF NOT EXISTS laws(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,number TEXT NOT NULL,kind TEXT NOT NULL,jurisdiction TEXT NOT NULL,category TEXT NOT NULL,language TEXT NOT NULL,version TEXT NOT NULL,status TEXT NOT NULL,url TEXT NOT NULL,body TEXT NOT NULL,filename TEXT,original BLOB,created TEXT DEFAULT CURRENT_TIMESTAMP)''')
 def render(content,**kw):
  session.setdefault('csrf',__import__('secrets').token_hex(32))
  return render_template_string(LAYOUT.replace('CONTENT',content),u=user(),csrf=session['csrf'],**kw)
 @app.get('/laws')
 def library():
  filters={k:request.args.get(k,'') for k in ('kind','jurisdiction','category','language','status')}; q=request.args.get('q','').strip()[:300]
  with db() as c:
   rows=c.execute('SELECT id,title,number,kind,jurisdiction,category,language,version,status,body FROM laws ORDER BY title,version DESC').fetchall()
  opts={k:sorted(set(r[k] for r in rows)) for k in filters}
  result=[r for r in rows if all(not v or r[k]==v for k,v in filters.items()) and (not q or all(w in norm(' '.join([r['title'],r['number'],r['body'],r['category']])) for w in norm(q).split()))]
  return render(LIST,rows=result,opts=opts,filters=filters,q=q)
 @app.post('/laws/extract')
 def extract_legislation():
  if user()['role']!='admin': abort(403)
  try:
   f=request.files.get('original')
   if not f or not f.filename: raise ValueError('Select a file first.')
   name,raw=law_import.read_file(f); body,warnings=law_import.extract(name,raw)
   return jsonify(body=body,metadata=law_import.metadata(body),warnings=warnings,articles=sum(bool(n) for n,_ in sections(body)))
  except Exception as e:
   return jsonify(error=str(e) if isinstance(e,(ValueError,UnicodeError)) else 'Cannot read this document. Check the file format and integrity.'),400
 @app.route('/laws/add',methods=['GET','POST'])
 def add():
  if user()['role']!='admin': abort(403)
  error=''
  if request.method=='POST':
   try:
    fields=[request.form.get(k,'').strip() for k in ('title','number','kind','jurisdiction','category','language','version','status','url')]
    if not all(fields[:8]) or any(len(x)>500 for x in fields): raise ValueError('Complete the metadata (max 500 characters per field).')
    if fields[7] not in ('Current (admin verified)','Historical','Unverified'): raise ValueError('Invalid status.')
    if fields[8] and (urlsplit(fields[8]).scheme not in ('http','https') or not urlsplit(fields[8]).hostname): raise ValueError('Use an HTTP(S) source URL.')
    body=request.form.get('body',''); f=request.files.get('original'); raw=None; filename=None
    if f and f.filename:
     filename=f.filename.rsplit('/',1)[-1].rsplit('\\',1)[-1][:200]; raw=f.read(10*1024*1024+1)
     if len(raw)>10*1024*1024 or not filename.lower().endswith(('.txt','.pdf','.docx')): raise ValueError('Use TXT, PDF or DOCX up to 10 MB.')
     if not body.strip() and filename.lower().endswith('.txt'): body=raw.decode('utf-8-sig')
    if not body.strip() or len(body)>2000000 or not request.form.get('verified'): raise ValueError('Provide the exact text (max 2 million characters) and confirm it against the source. Use Extract text & preview, then confirm the text.')
    with db() as c:
     lid=c.execute('INSERT INTO laws(title,number,kind,jurisdiction,category,language,version,status,url,body,filename,original) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(*fields,body,filename,raw)).lastrowid; log(c,'added legislation '+str(lid))
    return redirect('/laws/'+str(lid))
   except (ValueError,UnicodeError) as e: error=str(e)
  return render(ADD,error=error,v=request.form)
 @app.get('/laws/<int:lid>')
 def detail(lid):
  with db() as c: r=c.execute('SELECT * FROM laws WHERE id=?',(lid,)).fetchone()
  if not r: abort(404)
  return render(DETAIL,r=r,parts=sections(r['body']))
 @app.get('/laws/<int:lid>/original')
 def original(lid):
  with db() as c: r=c.execute('SELECT original,filename FROM laws WHERE id=?',(lid,)).fetchone()
  if not r or r['original'] is None: abort(404)
  return Response(r['original'],mimetype='application/octet-stream',headers={'Content-Disposition': 'attachment; filename="legislation'+('.pdf' if r['filename'].lower().endswith('.pdf') else '.docx' if r['filename'].lower().endswith('.docx') else '.txt')+'"'})
 @app.post('/laws/<int:lid>/status')
 def status(lid):
  if user()['role']!='admin': abort(403)
  value=request.form.get('status')
  if value not in ('Current (admin verified)','Historical','Unverified'): abort(400)
  with db() as c:
   if c.execute('UPDATE laws SET status=? WHERE id=?',(value,lid)).rowcount!=1: abort(404)
   log(c,'legislation status '+str(lid)+' '+value)
  return redirect('/laws/'+str(lid))

def answer(c,q,explicit=False,history=()):
 rows=c.execute('SELECT id,title,number,version,status,body FROM laws').fetchall()
 nq=norm(q); art=QUERY_ART.search(q); target=(art.group(1) or art.group(2)) if art else None
 matches=[r for r in rows if (r['title'] and norm(r['title']) in nq) or (r['number'] and len(r['number'])>=3 and re.search(r'(?<![\w-])'+re.escape(norm(r['number']))+r'(?![\w-])',nq))]
 if target and not matches:
  # Inherit a single explicitly cited source only from the latest legal reply.
  for h in list(history)[:2]:
   if h['role']=='assistant' and h['body'].startswith(PREFIX):
    try:
     ids={v['id'] for v in json.loads(h['body'][len(PREFIX):]).get('quotes',[])}
     if len(ids)==1 and not re.search(r'\b(?:of|under|din)\s+(?:the )?(?:law|act|regulation|legea)',nq): matches=[r for r in rows if r['id'] in ids]
    except (ValueError,KeyError,TypeError): pass
    break
 prior=bool(history and any(r['role']=='assistant' and r['body'].startswith(PREFIX) for r in history[:2]))
 if not (explicit or LEGAL.search(nq) or matches or prior): return None
 if target:
  ranked=[(r,num,body) for r in (matches or rows) for num,body in sections(r['body']) if num==target]
  if len({r['id'] for r,_,_ in ranked})>1:
   ids={r['id'] for r,_,_ in ranked}; return PREFIX+json.dumps({'note':'Specify the law title or number. Multiple laws contain this article.','choices':[{'id':r['id'],'title':r['title'],'version':r['version']} for r in rows if r['id'] in ids]},ensure_ascii=False)
  result=[dict(id=r['id'],title=r['title'],number=r['number'],version=r['version'],status=r['status'],article=num,text=body.strip(),translation=bool(re.search(r'machine translated by google',r['body'],re.I))) for r,num,body in ranked]
 else:
  result=legal_rank.rank(q,matches or rows,sections)
 originals={r['id']:r['body'] for r in rows}
 result=[v for v in result if v['text'] and v['text'] in originals.get(v['id'],'')]
 if not result: return PREFIX+json.dumps({'note':'No sufficiently relevant provision found. Try the official law title, article number or a more specific legal topic.'})
 return PREFIX+json.dumps({'note':'Selected verbatim passages from the local library. Layout whitespace and standalone machine-translation headers may be removed; wording is unchanged. No AI interpretation. Check the source version and status.','quotes':result},ensure_ascii=False)

def formatted(body):
 try: data=json.loads(body[len(PREFIX):])
 except ValueError: return Markup('<p>Legal reference unavailable.</p>')
 e=lambda s:html.escape(str(s)); out='<p><strong>Legal Library · Original text</strong></p><p>'+e(data.get('note',''))+'</p>'
 for i,r in enumerate(data.get('quotes',[]),1):
  out+='<section style="margin:18px 0"><strong>'+e(r['title'])+' · '+e(r['number'])+' · '+e(r['version'])+' · '+e(r['status'])+'</strong><div style="white-space:pre-wrap;border-left:3px solid #08777b;padding:12px;background:#f3f6fa">'+'“'+e(r['text'])+'”</div><a style="display:inline-block;background:#e4efef;color:#075b60;padding:4px 10px;border-radius:20px" href="/laws/'+str(int(r['id']))+('#article-'+e(r['article']) if r['article'] else '')+'">['+str(i)+'] '+e(r['title'])+' · '+e(('Article '+r['article'] if r['article'] else 'Full text')+(' · paragraph '+r['paragraph'] if r.get('paragraph') else ''))+' ↗</a>'+('<p><small>Warning: stored source contains a machine-translation marker; verify against the authoritative original.</small></p>' if r.get('translation') else '')+'</section>'
 for r in data.get('choices',[]): out+='<p><a href="/laws/'+str(int(r['id']))+'">'+e(r['title'])+' · '+e(r['version'])+'</a></p>'
 return Markup(out)

LAYOUT='''<!doctype html><html lang="en"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>KnowBridge · Legal Library</title><link rel="icon" type="image/png" href="/static/favicon.png"><link rel="stylesheet" href="/static/accessibility.css"><script src="/static/accessibility.js" defer></script><style>
:root{--ink:#17263d;--muted:#65758a;--nav:#14233b;--accent:#087f78;--line:#dce4ec;--bg:#f4f7fb;--paper:#fff;--shadow:0 8px 26px #17263d0a}*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg);font:15px/1.65 'Segoe UI',system-ui,sans-serif}a{color:#08716c;text-decoration:none}a:hover{text-decoration:underline}h1,h2,h3{letter-spacing:-.035em;line-height:1.25}h1{font-size:clamp(28px,3vw,38px);margin:0 0 12px}h2{font-size:23px}p{margin:10px 0 18px}small{color:var(--muted)}aside{position:fixed;inset:0 auto 0 0;width:272px;background:var(--nav);color:#eaf1fa;display:flex;flex-direction:column;padding:25px 20px;gap:8px;overflow:auto}aside a{display:block;color:#d6e0ee;padding:10px 13px;border-radius:9px;margin:2px 0;font-weight:500;overflow-wrap:anywhere}aside a:hover,aside a.active,aside a[aria-current=page]{background:#ffffff16;color:white;text-decoration:none}aside small,.tag{color:#a7bacd;font-size:12px}.brand{font-weight:750;font-size:21px;letter-spacing:.02em;display:flex;align-items:center;gap:10px}.brand:before{content:'';display:block;flex:0 0 42px;width:42px;height:42px;border-radius:10px;background: url('/static/knowbridge-logo.png') center/contain no-repeat;box-shadow:none}.tag{margin:0 0 20px 45px}.navlabel{font-size:10px;letter-spacing:1.4px;font-weight:700;color:#9eb0c8;margin:16px 12px 4px}.account{margin-top:auto;border-top:1px solid #ffffff20;padding-top:16px;color:#c5d3e2;font-size:13px}.account form,aside form{margin:6px 0 0;padding:0;border:0;background:none;box-shadow:none}aside button{width:100%;text-align:left}aside .account button{background:#ffffff12;color:white}main{margin-left:272px;padding:48px clamp(24px,4vw,64px);max-width:1450px}.panel,article,.legal main form{background:white;border:1px solid var(--line);border-radius:16px;padding:24px;margin:18px 0;box-shadow:var(--shadow);overflow-wrap:anywhere}article,.notice{white-space:pre-wrap}label{font-weight:600;font-size:13px;color:#34465e}input,textarea,select,button{font:inherit;max-width:100%}input:not([type=checkbox]),textarea,select{display:block;width:100%;padding:11px 13px;border:1px solid #cbd6e2;border-radius:9px;background:#fff;margin:6px 0 16px;color:var(--ink)}input[type=file]{font-size:13px;background:#f8fafc;border-style:dashed}input::file-selector-button{border:0;background:#e6f2f1;color:#075e59;border-radius:6px;padding:7px 10px;margin-right:10px;cursor:pointer}input[type=checkbox]{accent-color:var(--accent);width:16px;height:16px;vertical-align:middle}textarea{min-height:130px;resize:vertical}button,.btn{border:0;border-radius:9px;background:var(--accent);color:white;padding:10px 17px;font-weight:650;cursor:pointer;display:inline-block}button:hover,.btn:hover{background:#066a64;text-decoration:none}button:disabled{opacity:.5;cursor:wait}button.secondary{background:#e8eef5;color:#35465c}button[value=rejected],button[name=delete]{background:#fff0ef;color:#a33c36}a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:3px solid #39b9aa;outline-offset:3px}.notice,.error{background:#e7f5f2;border:1px solid #c5e7df;padding:14px 18px;border-radius:10px;margin:16px 0}.error{background:#fff1f0;color:#9b3030;border-color:#f3cdca}.login{min-height:100vh;display:grid;grid-template-columns:1.05fr 1fr}.intro{background:radial-gradient(ellipse at 10% 85%,#167d83 0,transparent 55%),linear-gradient(145deg,#14233b,#1b3d58);color:white;padding:clamp(32px,7vw,100px);display:flex;flex-direction:column;justify-content:center;position:relative;overflow:hidden}.intro h1{font-size:clamp(38px,5vw,68px);max-width:630px;letter-spacing:-.055em}.intro p{color:#c3d6e6;max-width:440px;font-size:17px}.eyebrow{font-size:12px;letter-spacing:2px;color:#75e3cc;font-weight:700;margin-bottom:30px}.loginarea{display:grid;place-items:center;padding:32px}.loginbox{width:min(100%,440px);padding:36px;background:white;border:1px solid var(--line);border-radius:22px;box-shadow:0 20px 70px #17263d10}.loginbox h2{margin-top:30px;font-size:30px}.loginbox button{width:100%}.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.quote{white-space:pre-wrap;overflow-wrap:anywhere;font-family:Georgia,serif;line-height:1.85}.legal article a strong{font-size:18px}.legal article p{margin:7px 0}.legal main>p .btn{margin-left:12px}.legal main>form>input[name=q]{font-size:16px;padding:15px}.legal aside h2{font-size:21px}.legal main>form>a{margin-left:12px}.legal article:hover{border-color:#a9c8c8}.chat main{padding:0;max-width:none;min-height:100vh;display:flex;flex-direction:column;background:#fff}.chat aside nav{overflow:auto;flex:1;min-height:80px}.chat aside>form:first-of-type button{background:#087f78;text-align:center}.chat header{position:sticky;top:0;z-index:2;background:#fffffff5;border-bottom:1px solid var(--line);padding:15px 26px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.chat header>strong{font-size:17px}.tools{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.tools form{display:flex;gap:6px;align-items:center}.tools input:not([type=checkbox]){width:145px;margin:0;padding:7px;font-size:13px}.tools button{padding:7px 10px;font-size:12px}.feed{width:min(880px,100%);margin:0 auto;padding:36px 28px;flex:1}.feed>h1{margin-top:clamp(25px,10vh,110px);font-size:36px}.feed>p{color:var(--muted)}.message{margin:24px 0;overflow-wrap:anywhere}.user{background:#eef3f8;border:1px solid #e3eaf1;border-radius:20px 20px 5px 20px;padding:14px 20px;max-width:83%;margin-left:auto;white-space:pre-wrap}.assistant{padding:8px 0 20px;border-bottom:1px solid #eef2f6}.assistant>strong{display:flex;align-items:center;gap:9px;font-size:12px;letter-spacing:.07em;color:#087f78}.assistant>strong:before{content:'K';display:grid;place-items:center;width:28px;height:28px;border-radius:9px;background:#087f78;color:white;font-size:16px}.assistant h1,.assistant h2,.assistant h3{color:#125d60}.assistant img{max-width:100%;height:auto;border-radius:12px}.assistant table{border-collapse:collapse;display:block;overflow:auto;max-width:100%}td,th{padding:10px;border:1px solid var(--line)}th{background:#e7f3f2}pre{background:#17263d;color:white;padding:16px;border-radius:12px;overflow:auto}blockquote{border-left:3px solid #087f78;padding-left:14px;color:#526b7a}.composer{position:sticky;bottom:0;background:#fff;padding:12px 24px 20px;z-index:1}.composer form{max-width:880px;margin:auto;display:flex;align-items:flex-end;gap:12px;border:1px solid #cbd8e4;border-radius:20px;padding:14px;box-shadow:0 8px 35px #17263d12}.composer textarea{min-height:68px;border:0;background:#f7f9fc;margin:8px 0 0;padding:12px}.composer input[type=file]{display:inline-block;width:auto;max-width:100%;margin:4px 0;padding:4px;border:0;background:none}.composer label{display:inline-block;margin-right:12px;font-size:12px}.composer button{min-width:85px;height:46px}.step{background:#e2f2f0;border:1px solid #82b8b5;border-radius:10px;padding:12px;text-align:center;color:#155b60}.diagram{max-width:440px;margin:20px auto}.arrow{text-align:center;color:#08777b;font-size:22px}.pending{color:#08777b;animation:pulse 1.4s infinite}@keyframes pulse{50%{opacity:.35}}@media(prefers-reduced-motion:reduce){.pending{animation:none}}@media(max-width:820px){aside{position:static;width:auto;max-height:none;padding:18px}main,.chat main{margin:0}.chat aside nav{max-height:160px}.login{grid-template-columns:1fr}.intro{padding:35px}.loginarea{padding:20px}.loginbox{padding:25px}.chat header{position:static}.composer{padding:10px}.feed{padding:20px}.composer form{flex-wrap:wrap}.composer form>div{min-width:0}.user{max-width:95%}}
 .docgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px;margin:20px 0}.doccard{display:block;background:white;border:1px solid #dce4ec;border-radius:16px;padding:22px;min-height:145px;overflow-wrap:anywhere;box-shadow:0 6px 20px #17263d08}.doccard:hover{border-color:#087f78;text-decoration:none}.doccard strong{display:block;font-size:17px;margin:12px 0}.preview{max-width:920px;margin:24px auto;padding:24px}.docbody{white-space:pre-wrap;overflow-wrap:anywhere;user-select:text}.accountgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px}.accountgrid form{margin:0}.accountgrid article{margin:0}.auditlist{max-height:420px;overflow:auto}.auditlist article{padding:10px 16px;margin:5px 0}.pillstatus{font-size:12px;color:#087f78;font-weight:600}@media print{aside,.no-print,button{display:none!important}main,.preview{margin:0!important;padding:0!important;max-width:none!important}body{background:white!important}article{border:0!important;box-shadow:none!important}}</style><link rel="stylesheet" href="/static/navigation.css"><body class="legal">''' + SIDEBAR + '''<main>CONTENT</main><script src="/workspace.js" defer></script></body></html>'''
LIST='''<h1>Legal Library</h1><p>Search institutional legislation and read the original text. {% if u.role=='admin' %}<a class=btn href=/laws/add>+ Add legislation</a>{% endif %}</p><form method=get><label>Search legislation</label><input name=q value="{{q}}" placeholder="Title, number, keyword or provision"><div class=filters>{% for k,values in opts.items() %}<label>{{k|capitalize}}<select name="{{k}}"><option value="">All</option>{% for v in values %}<option {% if filters[k]==v %}selected{% endif %}>{{v}}</option>{% endfor %}</select></label>{% endfor %}</div><button>Search</button> <a href=/laws>Clear filters</a></form><p>{{rows|length}} results</p><div class=docgrid>{% for r in rows %}<a class=doccard data-preview href="/laws/{{r.id}}" target="_blank" rel="noopener"><strong>{{r.title}}</strong><p>{{r.kind}} · {{r.number}} · {{r.jurisdiction}} · {{r.category}}</p><small>{{r.language}} · {{r.version}} · {{r.status}}</small></a>{% else %}<p>No matching legislation.</p>{% endfor %}</div>'''
ADD='''<h1>Add legislation</h1><p>Upload the original law, extract its text locally, review the result and publish. No AI interpretation is used.</p>{% if error %}<p class=error>{{error}}</p>{% endif %}<form method=post enctype=multipart/form-data><input type=hidden name=csrf value="{{csrf}}"><label>Original file<input type=file name=original accept=".pdf,.docx,.txt"></label><button type=button id=extract-law>Extract text &amp; preview</button><p id=extract-status role=status aria-live=polite></p><h2>Review metadata</h2>{% for k,label in [('title','Official title'),('number','Act number / year'),('kind','Type of act'),('jurisdiction','Jurisdiction'),('category','Subject category'),('language','Language'),('version','Version / consolidation date'),('url','Official source URL (optional)')] %}<label>{{label}}<input name="{{k}}" value="{{v.get(k,'')}}" {% if k!='url' %}required{% endif %}></label>{% endfor %}<label>Status<select name=status>{% for s in ['Unverified','Current (admin verified)','Historical'] %}<option {% if v.get('status')==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select></label><h2>Review extracted text</h2><label>Exact legislative text<textarea name=body rows=20>{{v.get('body','')}}</textarea></label><label><input type=checkbox name=verified required> I checked the text against the authoritative source.</label><p><button>Publish legislation</button></p></form><script src="/static/law-import.js" defer></script>'''
DETAIL='''<button data-print class=no-print>Print legislation</button> <a class=no-print href=/laws>← Legal Library</a><h1>{{r.title}}</h1><p>{{r.kind}} · {{r.number}} · {{r.jurisdiction}} · {{r.category}} · {{r.language}}</p><p>Version: {{r.version}} · {{r.status}}</p>{% if r.url %}<p><a href="{{r.url}}" target=_blank rel=noopener>Official source ↗</a> (external)</p>{% endif %}{% if r.filename %}<p><a href="/laws/{{r.id}}/original">Download original document</a></p>{% endif %}{% if u.role=='admin' %}<form class=no-print method=post action="/laws/{{r.id}}/status"><input type=hidden name=csrf value="{{csrf}}"><label>Version status<select name=status>{% for s in ['Unverified','Current (admin verified)','Historical'] %}<option {% if r.status==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select></label><button>Update status</button></form>{% endif %}<article><h2>Original text</h2>{% if parts and parts[0][0] %}<details><summary>Full stored text (including introductory material)</summary><div class=quote>{{r.body}}</div></details>{% for num,part in parts %}<section id="article-{{num}}" style="scroll-margin-top:20px"><div class=quote>{{part}}</div></section>{% endfor %}{% else %}<div class=quote>{{r.body}}</div>{% endif %}</article>'''

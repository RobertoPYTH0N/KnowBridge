"""Local human support and knowledge governance extension."""
from flask import request, session, abort, redirect, render_template_string, Response
import json, re
from datetime import date

SCHEMA='''
CREATE TABLE IF NOT EXISTS profiles(name TEXT PRIMARY KEY,department TEXT DEFAULT '',expertise TEXT DEFAULT '',senior INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY,owner TEXT NOT NULL,expert TEXT NOT NULL,title TEXT NOT NULL,question TEXT NOT NULL,context TEXT NOT NULL,kind TEXT NOT NULL,status TEXT DEFAULT 'open',created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS case_replies(id INTEGER PRIMARY KEY,case_id INTEGER,author TEXT,body TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS case_images(case_id INTEGER,message_id INTEGER,image BLOB,PRIMARY KEY(case_id,message_id));
CREATE TABLE IF NOT EXISTS gaps(id INTEGER PRIMARY KEY,topic TEXT,reason TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,status TEXT DEFAULT 'open');
CREATE TABLE IF NOT EXISTS doc_governance(kid INTEGER PRIMARY KEY,department TEXT DEFAULT '',review_due TEXT DEFAULT '',previous INTEGER);
CREATE TABLE IF NOT EXISTS risks(id INTEGER PRIMARY KEY,topic TEXT,criticality INTEGER,holders INTEGER,successors INTEGER,documented INTEGER,note TEXT);
'''
NAV='<a href="/expert">Expert Desk</a><a href="/governance">Knowledge Governance</a>'
CSS='''<style>.kbgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}.kbcard{background:white;border:1px solid #dce4ec;border-radius:16px;padding:20px;margin:12px 0;overflow-wrap:anywhere}.kbcard h3{margin-top:0}.kbmuted{color:#60748a;font-size:13px}.kbquote{white-space:pre-wrap;background:#f4f7fb;padding:14px;border-radius:10px;overflow-wrap:anywhere}.kbcard img{max-width:100%}.kbcard label{display:block;margin-top:8px}.kbtag{display:inline-block;background:#e5f3f1;color:#087f78;padding:5px 10px;border-radius:30px;font-size:12px}.kbcard details{margin:12px 0}.kbcard summary{cursor:pointer;font-weight:600}</style>'''

def register(app,db,user,log,shell,formatted):
 with db() as c: c.executescript(SCHEMA)
 def show(title,body,**kw):
  return render_template_string(shell.replace('<h1>{{title}}</h1>','<h1>{{title}}</h1>'+CSS+body,1),title=title,u=user(),csrf=session['csrf'],**kw)
 def field(n,limit=4000):
  v=request.form.get(n,'').strip()
  if not v or len(v)>limit: abort(400)
  return v
 def integer(n,lo,hi):
  try: v=int(request.form.get(n,''))
  except ValueError: abort(400)
  if not lo<=v<=hi: abort(400)
  return v
 def manager(): return user()['role'] in ('admin','reviewer')
 def admin():
  if user()['role']!='admin': abort(403)
 def accessible(c,case):
  r=c.execute('SELECT * FROM cases WHERE id=?',(case,)).fetchone()
  if not r or user()['name'] not in (r['owner'],r['expert']): abort(404)
  return r
 @app.route('/expert',methods=['GET','POST'])
 def expert_desk():
  u=user()['name']; tid=request.args.get('chat',type=int)
  with db() as c:
   seniors=c.execute('SELECT p.* FROM profiles p JOIN users u ON u.name=p.name WHERE p.senior=1 AND p.name<>? ORDER BY p.department,p.name',(u,)).fetchall()
   people=c.execute('SELECT u.name,u.role,p.department,p.expertise,p.senior FROM users u LEFT JOIN profiles p ON p.name=u.name ORDER BY u.name').fetchall() if user()['role']=='admin' else []
   messages=[]
   if tid:
    if not c.execute('SELECT 1 FROM threads WHERE id=? AND owner=?',(tid,u)).fetchone(): abort(404)
    messages=c.execute('SELECT id,role,body FROM messages WHERE thread=? ORDER BY id',(tid,)).fetchall()
   if request.method=='POST':
    action=field('action',30)
    if action=='profile':
     admin(); name=field('name',100)
     if not c.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone(): abort(404)
     c.execute('INSERT OR REPLACE INTO profiles VALUES(?,?,?,?)',(name,request.form.get('department','')[:100],request.form.get('expertise','')[:500],int(request.form.get('senior')=='1'))); log(c,'updated expert profile '+name)
    elif action=='create':
     expert=field('expert',100)
     if expert not in [s['name'] for s in seniors]: abort(400)
     kind=field('kind',30)
     if kind not in ('procedure','mentoring','reverse mentoring','incorrect answer'): abort(400)
     chosen=set(request.form.getlist('message')); context=[dict(m) for m in messages if str(m['id']) in chosen]
     if chosen and (not request.form.get('consent') or len(context)!=len(chosen)): abort(400)
     # Store only deliberately selected messages, not access to entire conversation.
     cid=c.execute('INSERT INTO cases(owner,expert,title,question,context,kind) VALUES(?,?,?,?,?,?)',(u,expert,field('title',200),field('question'),json.dumps(context,ensure_ascii=False),kind)).lastrowid
     if request.form.get('images')=='1' and context:
      for m in context:
       shot=c.execute('SELECT image FROM screenshots WHERE message_id=?',(m['id'],)).fetchone()
       if shot: c.execute('INSERT INTO case_images VALUES(?,?,?)',(cid,m['id'],shot['image']))
     log(c,'opened expert case #'+str(cid)); return redirect('/expert/'+str(cid))
    else: abort(400)
    return redirect('/expert')
   cases=c.execute('SELECT * FROM cases WHERE owner=? OR expert=? ORDER BY id DESC',(u,u)).fetchall()
  return show('Expert Desk',DESK,seniors=seniors,people=people,messages=messages,tid=tid,cases=cases)
 @app.route('/expert/<int:cid>',methods=['GET','POST'])
 def case(cid):
  u=user()['name']
  with db() as c:
   r=accessible(c,cid)
   if request.method=='POST':
    act=field('action',30)
    if act=='reply' and r['status']=='open': c.execute('INSERT INTO case_replies(case_id,author,body) VALUES(?,?,?)',(cid,u,field('body')))
    elif act=='close' and r['owner']==u: c.execute("UPDATE cases SET status='resolved' WHERE id=?",(cid,))
    elif act=='reopen' and r['owner']==u and r['status']=='resolved': c.execute("UPDATE cases SET status='open' WHERE id=?",(cid,))
    elif act=='publish' and r['expert']==u and r['status']=='resolved':
     # Expert writes a fresh anonymized contribution, not a copied private chat.
     c.execute('INSERT INTO knowledge(author,title,body,submitted_at) VALUES(?,?,?,CURRENT_TIMESTAMP)',(u,field('title',200),field('body',12000)))
    elif act=='withdraw' and r['owner']==u:
     c.execute("UPDATE cases SET context='[]',question='',status='withdrawn' WHERE id=?",(cid,)); c.execute('DELETE FROM case_images WHERE case_id=?',(cid,)); c.execute('DELETE FROM case_replies WHERE case_id=?',(cid,))
    else: abort(403)
    log(c,'expert case '+act+' #'+str(cid)); return redirect('/expert/'+str(cid))
   replies=c.execute('SELECT * FROM case_replies WHERE case_id=? ORDER BY id',(cid,)).fetchall(); images={x[0] for x in c.execute('SELECT message_id FROM case_images WHERE case_id=?',(cid,))}
  return show('Expert case',CASE,r=r,context=json.loads(r['context']),replies=replies,images=images,fmt=formatted)
 @app.get('/expert/<int:cid>/image/<int:mid>')
 def case_image(cid,mid):
  with db() as c:
   accessible(c,cid); r=c.execute('SELECT image FROM case_images WHERE case_id=? AND message_id=?',(cid,mid)).fetchone()
  if not r: abort(404)
  return Response(r[0],mimetype='image/png')
 @app.route('/governance',methods=['GET','POST'])
 def governance():
  with db() as c:
   if request.method=='POST':
    act=field('action',30)
    if act=='gap': c.execute('INSERT INTO gaps(topic,reason) VALUES(?,?)',(field('topic',200),field('reason')))
    elif act=='resolve':
     if not manager(): abort(403)
     c.execute("UPDATE gaps SET status='resolved' WHERE id=?",(integer('id',1,2147483647),))
    elif act=='document':
     admin(); kid=integer('kid',1,2147483647); prev=request.form.get('previous',''); prev=int(prev) if prev.isdigit() else None
     if not c.execute('SELECT 1 FROM knowledge WHERE id=?',(kid,)).fetchone() or (prev and (prev>=kid or not c.execute('SELECT 1 FROM knowledge WHERE id=?',(prev,)).fetchone())): abort(400)
     c.execute('INSERT OR REPLACE INTO doc_governance VALUES(?,?,?,?)',(kid,request.form.get('department','')[:100],request.form.get('due','')[:10],prev))
    elif act=='risk':
     admin(); c.execute('INSERT INTO risks(topic,criticality,holders,successors,documented,note) VALUES(?,?,?,?,?,?)',(field('topic',200),integer('criticality',1,3),integer('holders',0,10000),integer('successors',0,10000),integer('documented',0,1),field('note')))
    else: abort(400)
    log(c,'governance '+act); return redirect('/governance')
   gaps=c.execute("SELECT topic,COUNT(*) n,MAX(created) latest,MIN(id) id FROM gaps WHERE status='open' GROUP BY topic ORDER BY n DESC").fetchall() if manager() else []
   docs=c.execute("SELECT k.id,k.title,k.status,g.department,g.review_due,g.previous FROM knowledge k LEFT JOIN doc_governance g ON g.kid=k.id WHERE k.status='approved' ORDER BY k.id DESC").fetchall(); risks=c.execute('SELECT * FROM risks ORDER BY id DESC').fetchall() if manager() else []; docs=[d for d in docs if can_read(c,user(),d['id'])]
  return show('Knowledge Governance',GOV,gaps=gaps,docs=docs,risks=risks,manager=manager(),today=date.today().isoformat())
FORM='<form method="post"><input type="hidden" name="csrf" value="{{csrf}}">'
DESK='''<p>Get help from a colleague when the AI cannot guide you. Choose what to share; your private conversations remain private.</p><div class=kbgrid><section class=kbcard><h3>Ask an expert</h3>'''+FORM+'''<input type=hidden name=action value=create><label>Topic<input name=title required maxlength=200></label><label>Request type<select name=kind><option>procedure</option><option>mentoring</option><option>reverse mentoring</option><option>incorrect answer</option></select></label><label>Expert<select name=expert required><option value="">Select a colleague</option>{% for s in seniors %}<option value="{{s.name}}">{{s.name}} · {{s.department or 'General'}} · {{s.expertise}}</option>{% endfor %}</select></label><label>What do you need help with?<textarea name=question required maxlength=4000></textarea></label>{% if messages %}<details open><summary>Choose conversation messages to share</summary>{% for m in messages %}<label><input type=checkbox name=message value="{{m.id}}"> {{m.role}}</label><div class=kbquote>{{m.body}}</div>{% endfor %}<label><input type=checkbox name=consent value=1> I have checked the selected messages for confidential information and agree to share them.</label><label><input type=checkbox name=images value=1> Include screenshots attached to selected messages (check for sensitive data).</label></details>{% endif %}<button {% if not seniors %}disabled{% endif %}>Send request</button></form>{% if not seniors %}<p>No experts configured. Ask your administrator to assign an expert profile.</p>{% endif %}</section><section class=kbcard><h3>My requests &amp; incoming cases</h3>{% for r in cases %}<p><span class=kbtag>{{r.status}}</span> <a href="/expert/{{r.id}}">{{r.title}}</a><br><small>{{r.owner}} → {{r.expert}} · {{r.kind}} · {{r.created}}</small></p>{% else %}<p>No cases yet.</p>{% endfor %}</section></div>{% if people %}<h2>Expert directory · administrator</h2><div class=kbgrid>{% for p in people %}<section class=kbcard>'''+FORM+'''<input type=hidden name=action value=profile><input type=hidden name=name value="{{p.name}}"><h3>{{p.name}} · {{p.role}}</h3><label>Department<input name=department value="{{p.department or ''}}"></label><label>Expertise / areas of responsibility<textarea name=expertise>{{p.expertise or ''}}</textarea></label><label><input type=checkbox name=senior value=1 {% if p.senior %}checked{% endif %}> Available as mentor / expert</label><button>Save profile</button></form></section>{% endfor %}</div>{% endif %}'''
CASE='''<p><a href=/expert>← Expert Desk</a></p><section class=kbcard><span class=kbtag>{{r.status}}</span><h2>{{r.title}}</h2><p>{{r.owner}} → {{r.expert}} · {{r.kind}}</p>{% if r.status!='withdrawn' %}<div class=kbquote>{{r.question}}</div>{% endif %}</section>{% if r.status!='withdrawn' %}<details class=kbcard open><summary>Shared AI conversation · selected snapshot</summary>{% for m in context %}<h4>{{m.role}}</h4>{% if m.role=='assistant' %}{{fmt(m.body)}}{% else %}<div class=kbquote>{{m.body}}</div>{% endif %}{% if m.id in images %}<img src="/expert/{{r.id}}/image/{{m.id}}" alt="Shared screenshot">{% endif %}{% else %}<p>No messages shared.</p>{% endfor %}</details><section class=kbcard><h3>Human guidance</h3>{% for x in replies %}<p><b>{{x.author}}</b> · <small>{{x.created}}</small></p><div class=kbquote>{{x.body}}</div>{% endfor %}{% if r.status=='open' %}'''+FORM+'''<input type=hidden name=action value=reply><textarea name=body required placeholder="Explain the next step, cite the procedure or ask a question"></textarea><button>Send reply</button></form>{% endif %}{% if r.owner==u.name %}'''+FORM+'''<button name=action value="{{'close' if r.status=='open' else 'reopen'}}">{{'Mark resolved' if r.status=='open' else 'Reopen'}}</button> <button name=action value=withdraw>Withdraw shared context and replies</button></form>{% endif %}</section>{% if r.status=='resolved' and r.expert==u.name %}<section class=kbcard><h3>Preserve the solution</h3><p>Write an anonymized reusable procedure. It will require independent approval before AI use.</p>'''+FORM+'''<input type=hidden name=action value=publish><input name=title required placeholder=Title><textarea name=body required placeholder="Validated steps; no private data"></textarea><button>Submit knowledge for approval</button></form></section>{% endif %}{% endif %}'''
GOV='''<p>Maintain institutional knowledge and identify gaps before they become operational risks.</p><section class=kbcard><h3>Report missing knowledge</h3>'''+FORM+'''<input name=topic required placeholder="Process or topic"><textarea name=reason required placeholder="What information is missing?"></textarea><button name=action value=gap>Report gap</button></form></section>{% if manager %}<h2>Knowledge gaps</h2><div class=kbgrid>{% for g in gaps %}<section class=kbcard><h3>{{g.topic}}</h3><p>{{g.n}} open reports · {{g.latest}}</p>'''+FORM+'''<input type=hidden name=id value={{g.id}}><button name=action value=resolve>Resolve one report</button></form></section>{% else %}<p>No reported gaps.</p>{% endfor %}</div>{% endif %}<h2>Document lifecycle</h2><div class=kbgrid>{% for d in docs %}<section class=kbcard><h3>{{d.title}}</h3><p>Department: {{d.department or 'General'}} · Review: {{d.review_due or 'Not scheduled'}}</p>{% if d.review_due and d.review_due<=today %}<span class=kbtag>Review due</span>{% endif %}<p><a href="/knowledge/{{d.id}}" data-preview>Current document</a>{% if d.previous %} · <a href="/knowledge/{{d.previous}}" data-preview>Previous version</a>{% endif %}</p>{% if u.role=='admin' %}'''+FORM+'''<input type=hidden name=kid value={{d.id}}><label>Department<input name=department value="{{d.department or ''}}"></label><label>Review date<input type=date name=due value="{{d.review_due or ''}}"></label><label>Previous approved version ID<input name=previous type=number min=1 value="{{d.previous or ''}}"></label><small>Document ID: {{d.id}}</small><br><button name=action value=document>Save governance</button></form>{% endif %}</section>{% else %}<p>No approved documents.</p>{% endfor %}</div>{% if manager %}<h2>Institutional Knowledge Risk Monitor</h2><p>Human-entered process indicators, not employee rankings. High priority: critical process with no successor or no documentation.</p>{% if u.role=='admin' %}<section class=kbcard>'''+FORM+'''<input name=topic required placeholder="Critical process"><label>Criticality (1–3)<input name=criticality type=number min=1 max=3 required></label><label>Knowledge holders<input name=holders type=number min=0 required></label><label>Prepared successors<input name=successors type=number min=0 required></label><label>Documented<select name=documented><option value=0>No</option><option value=1>Yes</option></select></label><textarea name=note required placeholder="Evidence and planned mitigation"></textarea><button name=action value=risk>Add risk record</button></form></section>{% endif %}<div class=kbgrid>{% for r in risks %}<section class=kbcard><span class=kbtag>{{'High priority' if r.criticality==3 and (not r.successors or not r.documented) else 'Review required' if r.holders<=1 or not r.successors or not r.documented else 'Lower priority'}}</span><h3>{{r.topic}}</h3><p>Holders {{r.holders}} · Successors {{r.successors}} · Documented {{'Yes' if r.documented else 'No'}}</p><div class=kbquote>{{r.note}}</div></section>{% endfor %}</div>{% endif %}'''


def can_read(c,u,kid):
 if u['role'] in ('admin','reviewer'): return True
 r=c.execute("SELECT k.author,COALESCE(g.department,'') department FROM knowledge k LEFT JOIN doc_governance g ON g.kid=k.id WHERE k.id=?",(kid,)).fetchone()
 if not r: return False
 if r['author']==u['name'] or not r['department']: return True
 p=c.execute('SELECT department FROM profiles WHERE name=?',(u['name'],)).fetchone()
 return bool(p and p['department']==r['department'])

def visual_allowed(db,u,vid):
 with db() as c:
  r=c.execute('SELECT knowledge_id FROM visuals WHERE id=?',(vid,)).fetchone()
  return bool(r and can_read(c,u,r[0]))

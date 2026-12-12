import ast, sqlite3, unittest
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment
import dashboard
from navigation import SIDEBAR

def schema():
 c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
 c.executescript('''CREATE TABLE users(name TEXT,role TEXT); CREATE TABLE knowledge(id INTEGER,author TEXT,status TEXT,submitted_at TEXT); CREATE TABLE audit(actor TEXT,event TEXT,at TEXT); CREATE TABLE laws(id INTEGER); CREATE TABLE threads(id INTEGER); CREATE TABLE messages(role TEXT); CREATE TABLE screenshots(id INTEGER); CREATE TABLE visuals(knowledge_id INTEGER);''')
 tree=ast.parse(Path(__file__).with_name('expert.py').read_text())
 for n in tree.body:
  if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCHEMA' for t in n.targets): c.executescript(ast.literal_eval(n.value))
 return c
class DashboardTests(unittest.TestCase):
 def test_empty(self):
  c=schema(); d=dashboard.collect(c); self.assertEqual(d['total'],0); self.assertIsNone(d['approval_rate']); self.assertIsNone(d['resolution_rate']); self.assertEqual(len(d['trend']),14)
  self.assertIn('Knowledge validation',Environment().from_string(dashboard.BODY).render(d=d))
 def test_metrics(self):
  c=schema(); c.executescript("""INSERT INTO users VALUES('admin','admin'),('expert','reviewer'),('employee','employee'); INSERT INTO knowledge VALUES(1,'employee','approved',CURRENT_TIMESTAMP),(2,'expert','pending',CURRENT_TIMESTAMP),(3,'employee','rejected',NULL); INSERT INTO cases(owner,expert,title,question,context,kind,status) VALUES('employee','expert','test','private','[]','procedure','resolved'),('employee','expert','test','private','[]','mentoring','open'),('employee','expert','test','private','[]','incorrect answer','withdrawn'); INSERT INTO audit VALUES('employee','login',CURRENT_TIMESTAMP); INSERT INTO profiles(name,senior) VALUES('expert',1); INSERT INTO doc_governance(kid,review_due) VALUES(1,'2020-01-01'); INSERT INTO gaps(topic,reason) VALUES('procurement','missing'); INSERT INTO laws VALUES(1); INSERT INTO threads VALUES(1); INSERT INTO messages VALUES('user'),('assistant'); INSERT INTO screenshots VALUES(1); INSERT INTO visuals VALUES(1);""")
  d=dashboard.collect(c); self.assertEqual((d['total'],d['case_total'],d['users'],d['active'],d['experts'],d['due'],d['gaps'],d['laws'],d['questions']), (3,3,3,1,1,1,1,1,1)); self.assertEqual(d['approval_rate'],50); self.assertEqual(d['resolution_rate'],50); self.assertEqual(d['unknown_dates'],1); self.assertEqual(d['trend'][-1]['submitted'],2); self.assertEqual(d['trend'][-1]['cases'],3)
  out=Environment().from_string(dashboard.BODY).render(d=d); self.assertNotIn('private',out); self.assertIn('50%',out)
 def test_nav(self):
  t=Environment().from_string(SIDEBAR)
  for role in ['admin','reviewer','employee']:
   for path in ['/','/laws','/expert/1','/dashboard','/contributions']:
    out=t.render(u={'name':'test','role':role},request=SimpleNamespace(path=path),csrf='token',threads=[] if path=='/' else None,tid=None) if path=='/' else t.render(u={'name':'test','role':role},request=SimpleNamespace(path=path),csrf='token')
    self.assertEqual('href="/dashboard"' in out,role=='admin'); self.assertEqual('href="/admin"' in out,role=='admin'); self.assertEqual('href="/review"' in out,role!='employee'); self.assertLess(out.index('AI Assistant'),out.index('Legal Library'))
    if path=='/': self.assertLess(out.index('Knowledge Governance'),out.index('New chat'))
if __name__=='__main__': unittest.main()

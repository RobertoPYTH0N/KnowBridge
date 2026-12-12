"""Offline regression tests. All normative sentences below are synthetic fixtures."""
import ast, json, os, re, unittest
from pathlib import Path
from unittest.mock import patch
import legal_rank

# Execute the actual parser and answer function without importing Flask or starting a server.
source=ast.parse(Path(__file__).with_name('legal.py').read_text(encoding='utf-8'))
names={'PREFIX','ARTICLE','QUERY_ART','LEGAL','STOP'}
selected=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name in {'norm','sections','answer'} or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
import unicodedata
ns={'re':re,'json':json,'unicodedata':unicodedata,'legal_rank':legal_rank}
exec(compile(ast.Module(body=selected,type_ignores=[]),'legal.py','exec'),ns)
sections=ns['sections']
# Test headings match the user's reported document structure, not its legal wording.
DOC='''Article 2. Purpose of the Law
1. This Law regulates municipal institutions and the status of the mayor.
Article 3. Basic concepts
1. The mayor is the executive authority of the municipality.
Article 5. Functions of Municipalities
1. Municipalities perform functions through the mayor and the council.
Article 27. Powers of the Mayor
1. The mayor exercises the following powers:
    1) prepares plans;
    2) coordinates services;
2. The mayor performs other duties.
Article 30. Substitution of the Mayor
1. A deputy exercises the powers of the mayor during absence.
Article 31. Suspension of the powers of the Mayor
1. The powers of the Mayor may be suspended by a court ruling.
2. The powers of the Mayor may also be suspended in defined cases.
Article 42. Powers of the Municipal Council
1. The municipal council adopts its own decisions.
Article 43. Suspension of the powers of the Municipal Council
1. The municipal council may be suspended in defined cases.
'''
def row(body=DOC):
 return {'id':1,'title':'DEMONSTRATION LAW','number':'DEMO-1','version':'1','status':'Unverified','body':body}
class C:
 def __init__(self,body=DOC):self.body=body
 def execute(self,*a):return self
 def fetchall(self):return [row(self.body)]
class Tests(unittest.TestCase):
 def setUp(self):
  self.p=patch.object(legal_rank,'semantic_select',return_value=None);self.p.start();self.addCleanup(self.p.stop)
 def rank(self,q,body=DOC):return legal_rank.rank(q,[row(body)],sections)
 def test_mayor(self):
  for q in ['what does the mayor do','What are the powers of the mayor?','What are the mayor’s responsibilities?','What is the mayor responsible for?']:
   with self.subTest(q=q):
    r=self.rank(q);self.assertEqual([x['article'] for x in r],['27']);self.assertIn('2) coordinates services;',r[0]['text'])
 def test_suspension(self):
  r=self.rank('When can the mayor be suspended?');self.assertTrue(r);self.assertTrue(all(x['article']=='31' for x in r))
 def test_general_actor(self):
  self.assertEqual([x['article'] for x in self.rank('What does the municipal council do?')],['42'])
 def test_no_direct_article(self):
  self.assertEqual(self.rank('what does the mayor do','Article 31. Suspension of the powers of the Mayor\n1. The mayor may be suspended.'),[])
 def test_lithuanian_heading(self):
  d='27 straipsnis. Mero įgaliojimai\n1. Testas.\n31 straipsnis. Mero įgaliojimų sustabdymas\n1. Testas.'
  self.assertEqual([x['article'] for x in self.rank('what does the mayor do',d)],['27'])
 def test_integrity(self):
  result=ns['answer'](C(),'what does the mayor do',explicit=True)
  r=json.loads(result[len(ns['PREFIX']):])['quotes'];self.assertEqual(r[0]['article'],'27');self.assertIn(r[0]['text'],DOC)
 def test_article_lookup(self):
  result=ns['answer'](C(),'What does Article 31 say?',explicit=True)
  r=json.loads(result[len(ns['PREFIX']):])['quotes'];self.assertEqual(r[0]['article'],'31')
 def test_no_results(self):self.assertEqual(self.rank('What does the tax inspector do?'),[])
 def test_general_no_hardcoding(self):
  d=DOC.replace('Article 27. Powers of the Mayor','Article 97. Powers of the Mayor')
  self.assertEqual([x['article'] for x in self.rank('what does the mayor do',d)],['97'])
if __name__=='__main__':unittest.main()

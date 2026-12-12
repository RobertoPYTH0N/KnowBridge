"""Local intent routing and page-level retrieval; no network or model dependency."""
import re, unicodedata, math
from collections import Counter

def normalize(s):
 s=''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
 return re.sub(r'\b(acces|acess|acccess)\b','access',s)

MODULES={
 'login':('sign in','log in','login','autentificare'),
 'chat':('new chat','new conversation','start a conversation'),
 'screenshot':('attach screenshot','attach a screenshot','upload screenshot'),
 'teach':('teach the ai','upload a procedural manual','upload a manual','upload document','upload a document'),
 'review':('approval centre','approve a knowledge contribution','approve a contribution','approve contribution','knowledge validation'),
 'legal_search':('legal library','search legislation','search the legal library'),
 'legal_add':('add legislation','publish legislation','publish a legislative document','upload a law','add a law'),
 'expert':('expert desk','ask an expert','ask a human expert','senior colleague'),
 'monitor':('contribution monitor','monitor contributions','check whether my contribution was approved'),
 'governance':('knowledge governance','knowledge gap','missing knowledge'),
 'admin':('administration','user accounts','user role','reset a password','reset password'),
}
NAV=re.compile(r'\b(?:how|where|click|button|navigate|access|open|upload|add|publish|use|find|search|approve|attach|screen|cum|unde|apas|deschid|incarc|acces\w*)\b')
STRONG_LEGAL=re.compile(r'\b(?:article|articol\w*|art\.?|straipsn\w*)\s*\d+|\b(?:demo-\d+|gdpr)\b|\b(?:legal provisions|according to (?:the )?law|what does the law|text of the law|prevederi legale|ce spune legea)\b')
def module(s):
 s=normalize(s)
 for key in ('legal_add','review','monitor','screenshot','teach','expert','governance','admin','login','chat','legal_search'):
  if any(re.search(r'\b'+re.escape(x)+r'\b',s) for x in MODULES[key]): return key
 return None

def intent(q,ocr='',history=()):
 n=normalize(q); m=module(q)
 # Specific article/act requests override incidental UI vocabulary, except explicit UI navigation.
 ui=bool(m and NAV.search(n))
 if ui and not (STRONG_LEGAL.search(n) and re.search(r'\b(?:say|state|quote|provide|stipulate|text|prevederi|spune)\b',n)): return 'procedure'
 if STRONG_LEGAL.search(n): return 'legal'
 if ocr and (m or module(ocr) or re.search(r'\b(?:next|click|screen|step|here|apas)\b',n)): return 'procedure'
 if m: return 'procedure'
 if re.search(r'\b(?:legal|article|articles|articol\w*|statutory)\b',n): return 'legal'
 if re.fullmatch(r'(?:and )?(?:what about |show |quote )?(?:article |articolul )?\d+\??',n) and any(r['role']=='assistant' and r['body'].startswith('[[KB_LEGAL]]') for r in list(history)[:2]): return 'legal'
 if re.search(r'\b(?:law|laws|legislation|statute|regulation|directive|decree|lege\w*|legislati\w*|juridic\w*|istatym\w*)\b',n):
  if NAV.search(n) and re.search(r'\b(?:platform|knowbridge|library|button|screen|upload|publish)\b',n): return 'procedure'
  return 'legal'
 if re.search(r'\b(?:next|which button|what now|what should i click)\b',n): return 'procedure'
 if re.search(r'\b(?:how|where|cum|unde)\b',n) and re.search(r'\b(?:knowbridge|platform|procedure|procedur\w*)\b',n): return 'procedure'
 return 'general'

STOP=set('a an the do does did you your i me my is are was were be can could would should what how who when where why to of in on for and or it this that please show tell need want now next knowbridge user guide procedure visual guidance example question page click open use'.split())
def tokens(s):
 return {w for w in re.findall(r'\w+',normalize(s)) if w not in STOP and len(w)>1 and not w.isdigit()}
def screen_module(ocr):
 n=normalize(ocr)
 # Sidebar contains every module; prefer distinctive main-panel labels.
 for key,markers in [('review',('knowledge validation','awaiting your approval','review feedback')),('legal_add',('publish legislation','verified exact text')),('legal_search',('search legislation','type of act','jurisdiction')),('teach',('upload a document','additional notes','your contributions')),('monitor',('contribution history','employee participation')),('admin',('user category','create account','audit log')),('expert',('shared ai conversation','human guidance'))]:
  if any(x in n for x in markers): return key
 return None

def rank_visuals(q,ocr,rows):
 qt=tokens(q); ot=tokens(ocr); target=module(q) or screen_module(ocr); rows=list(rows); freq=Counter(w for r in rows for w in tokens(r['context']))
 def score(r):
  context=r['context']; lines=[x.strip() for x in context.splitlines() if x.strip()]; heading=' '.join(lines[:4]); ct=tokens(context); ht=tokens(heading); rm=module(heading)
  s=sum(1+math.log((len(rows)+1)/(freq[w]+1)) for w in qt&ct)+2*len(qt&ht)+.22*len(ot&ct)
  if target and rm==target: s+=12
  if target and rm and rm!=target: s-=6
  return s
 return [(s,r) for s,r in sorted(((score(r),r) for r in rows),key=lambda p:p[0],reverse=True) if s>=3][:3]

def steps(context):
 # Only extract actual numbered instructions, never synthesize unsupported steps.
 text=re.split(r'(?im)^\s*(?:Visual guidance:|Example question:|Prototype demonstration)',context)[0]
 matches=list(re.finditer(r'(?m)^\s*\d+[.)]\s+',text))
 if not matches: return []
 return [' '.join(text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)].split()) for i,m in enumerate(matches)][:12]

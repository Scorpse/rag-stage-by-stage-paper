"""Paired differences and causes behind the figures. Usage: HALF=working|unseen STUDY_WORK=... python make_data.py"""
import json,sys,os
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,"..","..","runner"))
from common import *; from judge import bare
from report import cause,CAUSES
G=json.load(open(path('main','grades','gemma4-12b-it-q4_K_M.json')))
I={q['id'] for q in questions('main')}; half=os.environ.get('HALF','working')
def load(f):
    d={}
    for x in read(path('main','answers',f+'.jsonl')):
        if x['id'] in I:
            x['right']=float(x['refused']) if x['kind']=='absent' else float(not x['refused'] and G.get(x['id'],{}).get(bare(x['answer']))=='right'); d[x['id']]=x
    assert len(d)==378,(f,len(d)); return d
q='qwen3-14b/'; a='app/'
W=[('1',q+'base0',q+'base0+reranker_bge-v2-m3'),('1',q+'base0',q+'base0+reranker_granite-rr'),('1',q+'base0',q+'base0+budget_3000'),('1',q+'base0',q+'base0+search_dense+splade-pp'),
('2',q+'base0',q+'base0+flow_second'),('2',q+'base0',q+'base0+flow_rounds'),('2',q+'base0',q+'base0+flow_agent'),('2',q+'base0',q+'base0+think_True'),
('3',q+'base1',q+'base1+reranker_granite-rr'),('3',q+'base1',q+'base1+reranker_bge-v2-m3'),('3',q+'base1',q+'base1+budget_3000'),('3',q+'base1',q+'base1+search_dense+splade-pp'),
('4',q+'base2',q+'base2+flow_second'),('4',q+'base2',q+'base2+flow_rounds'),('4',q+'base2',q+'base2+budget_3000'),
('5',q+'base2',q+'base2+flow_crag'),('5',q+'base2',q+'base2+flow_selfrag'),('5',q+'base2',q+'base2+search_dense+splade-pp'),
('6',q+'base3',q+'base3+reranker_bge-v2-m3'),('6',q+'base3',q+'base3+budget_3000'),('6',q+'base3',q+'base3+search_dense+splade-pp'),
('app',a+'b0-baseline-v3',a+'b1-thinking'),('app',a+'b1-thinking',a+'r3-granite'),('app',a+'b1-thinking',a+'p1-ten-passages'),('app',a+'r3-granite',a+'p2-granite-ten'),('app',a+'r3-granite',a+'l5-granite-crag'),('app2',a+'b0-baseline-v3',a+'r4-granite-fast')]
U=[('app',a+'b0-baseline-v3',a+'l5-granite-crag'),('script',q+'base0',q+'base3')]
S=[q+'base0',q+'base1',q+'base2',q+'base3',a+'b0-baseline-v3',a+'r3-granite',a+'l5-granite-crag']
if half=='unseen': W=U; S=[s for s in S if s not in(q+'base1',q+'base2')]
C={}
get=lambda f:C.setdefault(f,None) or C.__setitem__(f,load(f)) or C[f]
out={'pairs':[],'causes':{}}
for r,b,m in W:
    B,M=get(b),get(m); row={'round':r,'base':b,'method':m}
    for k in('lookup','chained','absent'):
        i=sorted(x for x in B if B[x]['kind']==k); z=boot([B[x]['right'] for x in i],[M[x]['right'] for x in i]); row[k]=[z[t] for t in('diff','low','high','p')]
    out['pairs'].append(row)
for s in S:
    D=get(s); out['causes'][s]={k:{c:sum(cause(x)==c for x in D.values() if x['kind']==k) for c in CAUSES}|{'right':int(sum(x['right'] for x in D.values() if x['kind']==k))} for k in('lookup','chained','absent')}
json.dump(out,open(os.path.join(H,'data',half+'.json'),'w'),indent=0)
for p in out['pairs']: print(p['round'],p['method'],*[(k,[round(100*v,1) for v in p[k][:3]]+[p[k][3]]) for k in('lookup','chained','absent')])
for s,c in out['causes'].items():
  for k in c: print(s,k,[(x,v) for x,v in c[k].items() if v])

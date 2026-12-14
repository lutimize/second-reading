import sys,json; sys.path[:0]=['data','.']
from policies import POLICIES; from second_reading.read import point,pick; from second_reading.mask import mask
K=json.load(open('data/dev_key.json',encoding='utf-8')); ok=[0]*5; n=0
for L,k in list(zip(json.load(open('data/dev_letters.json',encoding='utf-8')),K))[:int(sys.argv[1])]:
    f=point(mask(L['text'])[0]); c=pick(f['reason'],POLICIES[L['policy']]['clauses']) if f['reason'] else None; n+=1
    r=[f['reason']==k['reason'], c==k['true_clause'], bool(f['cited'])==bool(k['cited']), bool(f['letter_date']), bool(f['documents'])==bool(k['docs'])]
    ok=[a+b for a,b in zip(ok,r)]
    if not all(r): print(k['id'],k['kind'],r,f,c,'want',k['true_clause'],'|',k['reason'],flush=True)
print(n,ok)
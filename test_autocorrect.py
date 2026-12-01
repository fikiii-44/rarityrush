import os,tempfile,time
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
import server as s
city=s.THEMES[150]; school=s.THEMES[0]
for raw,word,typo in [('Beogard','beograd',True),('Beogrd','beograd',True),('Novi Sda','novi sad',True),('Вршaц','vršac',False),('Vrsac','vršac',False),('Pančevo','pančevo',False)]:
 k,p,c=s.lookup_detail(city,raw);assert (k,c)==(word,typo),(raw,k,c)
assert s.lookup_detail(school,'backpak')==('backpack',1,True)
assert s.lookup_detail(school,'schoolbag')==('backpack',1,False)
assert s.lookup_detail(city,'xyzxyz')==(None,0,False)
assert s.lookup_detail({'answers':{'bake':1,'cake':5},'aliases':{}},'lake')==(None,0,False)
assert s.lookup_detail({'answers':{'cat':1},'aliases':{}},'bat')==(None,0,False)

def call(t,p,**kw):return s.api('/'+p,kw,t)
t=s.api('/session',{},None)['token'];u=s.SESS[t]
for mode in ['journey','solo']:
 st=call(t,mode,lang='sr');r=s.ROOMS[s.ACTIVE[u]];r['themes'][0]=150
 j=call(t,'answer',answer='Beogard',round=1,code=st['code']);assert j['corrected'] and j['points']==1
 assert j['state']['status']==('break' if mode=='journey' else 'playing')
 if mode=='journey':
  assert 0<j['state']['remaining']<=2.5 and j['state']['round_result']['distance']==5
  r['until']=time.time()-.01;v=call(t,'state');assert v['round']==2
  try:call(t,'answer',answer='Beograd',round=1,code=st['code']);raise AssertionError('stale answer accepted')
  except ValueError:pass
  j=call(t,'answer',answer='zzzxzzz',round=2,code=st['code']);assert j['state']['status']=='break' and j['points']==0 and j['state']['round_result']['distance']==0
 else:
  j=call(t,'answer',answer='Beograd',round=1,code=st['code']);assert j['points']==0 and j['state']['status']=='playing'
 call(t,'leave')
print('Typo correction, exact priority, ambiguity rejection, Cyrillic, round transition, stale submission and duplicate protection passed.')

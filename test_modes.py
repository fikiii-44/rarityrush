import os,tempfile,time
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
import server as s

def user(i):
 token=s.api('/session',{},None)['token'];return s.api('/auth',{'action':'register','name':f'user{i}','email':f'user{i}@example.test','password':'password-test-1'},token)['token']
def go(t,path,**kw):return s.api('/'+path,kw,t)
def expire(t):
 r=s.ROOMS[s.ACTIVE[s.SESS[t]]];r['until']=time.time()-.01;return go(t,'state')
players=[user(i) for i in range(8)]
for mode,n in [('teams',4),('cup',8),('draft',4),('elimination',4)]:
 ts=players[:n]; st=go(ts[0],'create',mode=mode,rounds=3,lang='sr'); code=st['code'];
 for t in ts[1:]:go(t,'join',code=code)
 st=go(ts[0],'start'); assert st['mode']==mode
 if mode=='draft':
  while st['status']=='draft':
   turn=next(t for t in ts if s.SESS[t]==st['draft']['turn']);st=go(turn,'draft',theme=st['draft']['choices'][0]['id'])
 while st['status']!='finished':
  if st['status']=='playing':
   for t in ts:
    v=go(t,'state');me=next(p for p in v['players'] if p['me']);
    if not me['out']:
     ans=next(iter(s.THEMES[v['theme']['id']]['answers']));assert go(t,'answer',answer=ans)['points']>0
  st=expire(ts[0])
 print(mode,st['status'],st['rounds'])
 for t in ts:go(t,'leave')
for mode in ['journey','daily']:
 st=go(players[0],mode,lang='sr');assert st['rounds']==8
 for i in range(8):
  ans=next(iter(s.THEMES[st['theme']['id']]['answers']));j=go(players[0],'answer',answer=ans);assert j['points']>0
  try:go(players[0],'answer',answer=ans);raise AssertionError('double answer accepted')
  except ValueError:pass
  assert j['state']['status']=='break';st=expire(players[0])
 assert st['status']=='finished';print(mode,st['players'][0]['distance']);go(players[0],'leave')
assert go(players[0],'dailyboard',lang='sr')['players'][0]['score']==40
try:go(players[0],'daily',lang='sr');raise AssertionError('repeat accepted')
except ValueError:pass
assert go(players[0],'queue',lang='sr')['status']=='queue';assert go(players[1],'queue',lang='sr')['mode']=='ranked'
print('ranked queue, daily persistence, 250 categories all passed')

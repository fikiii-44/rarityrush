import os,tempfile,time,datetime
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
import server as s

def go(t,p,**kw):return s.api('/'+p,kw,t)
def reg(i,pw='strong-password-123'):
 t=go(None,'session')['token'];return go(t,'auth',action='register',name=f'player{i}',email=f'player{i}@example.test',password=pw)['token']
def advance(t):
 r=s.ROOMS[s.ACTIVE[s.SESS[t]]];r['until']=time.time()-.01;return go(t,'state')
a,b,c=[reg(i) for i in range(3)];test=reg(99,'admin123')
cl=go(a,'clan',action='create',name='Balkan Crew',tag='BALK')['clan'];code=cl['invite'];assert go(b,'clan',action='join',invite=code)['clan']['invite'] is None
try:go(test,'clan',action='create',name='Nope',tag='NO');raise AssertionError('test clan')
except ValueError:pass
assert go(a,'clan')['clan']['members'].__len__()==2
for i in range(5):
 assert go(a,'queue',lang='sr')['status']=='queue';st=go(b,'queue',lang='sr');code=st['code'];assert go(c,'spectate/list')['matches'][0]['code']==code
 assert go(c,'spectate/view',code=code)['history']==[]
 for j in range(3):
  st=go(a,'state');r=s.ROOMS[code];word=next(iter(s.THEMES[st['theme']['id']]['answers']));ans=go(a,'answer',answer=word,round=st['round'],code=code);assert ans['points']>0
  assert go(c,'spectate/view',code=code)['completed']==j
  st=advance(a);assert go(c,'spectate/view',code=code)['completed']==j+1
  st=advance(a)
 assert st['status']=='finished';go(a,'leave');go(b,'leave')
p=go(a,'session')['user'];assert p['streak']==5 and p['best']==5 and p['top250']==1 and p['season_wins']==5
assert go(b,'session')['user']['streak']==0
assert go(a,'clanboard')['clans'][0]['points']==15
# archived rankings; no reset of lifetime wins; soft reset; clan points reset
s.DB.execute('UPDATE rr_season SET start_day=? WHERE id=1',((datetime.date.today()-datetime.timedelta(days=61)).isoformat(),));s.DB.commit();before=p['elo'];p=go(a,'session')['user'];assert p['season']['id']==2 and p['elo']==1000+(before-1000)//2 and p['streak']==0 and p['best']==5 and p['wins']==5
assert go(a,'season')['past'][0]['name']=='player0';assert go(a,'clanboard')['clans'][0]['points']==0
# real stats, sample thresholds, one observation per user/day
for i in range(3,13):reg(i)
for u in [x['id'] for x in s.DB.execute('SELECT id FROM users WHERE test_account=0')]:
 for word in list(s.THEMES[0]['answers'])[:10]:s.COMP.observe(u,0,word);s.COMP.observe(u,0,word)
s.DB.commit();snap=s.COMP.snapshot(0);assert snap['total']>=130 and snap['users']==13;points,info=s.COMP.rarity(snap,'backpack',1);assert info['live'] and points==2
snapshot=s.COMP.snapshots([0],'2099-01-01','en');s.COMP.observe(s.SESS[a],0,'another');assert s.COMP.snapshots([0],'2099-01-01','en')==snapshot
assert go(a,'statistics')['themes']
# owner succession
assert go(a,'clan',action='leave')['clan'] is None;assert go(b,'clan')['clan']['owner']
print('Clan membership, clan points, spectator delay, win streak, Top 250, season rollover/archive, real rarity threshold, daily snapshot and test isolation passed.')

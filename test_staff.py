import os,tempfile,time
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
os.environ['RR_OWNER_EMAIL']='owner@example.test'
os.environ['RR_OWNER_SECRET']='owner-test-secret-long-enough'
import server as s

def go(t,p,**d):return s.api('/'+p,d,t)
def reg(name,pw='long-password-test'):
 t=go(None,'session')['token'];return go(t,'auth',action='register',name=name,email=name+'@example.test',password=pw)['token']
def denied(t,p,**d):
 try:go(t,p,**d)
 except ValueError:return
 raise AssertionError('Unauthorized: '+p)
owner=reg('owner');mod=reg('mod');qm=reg('questionmanager');a=reg('regular');b=reg('regular2');demo=reg('demo','admin123');oid=s.SESS[owner];mid=s.SESS[mod];qid=s.SESS[qm];aid=s.SESS[a];bid=s.SESS[b]
denied(demo,'staff/unlock',secret=os.environ['RR_OWNER_SECRET']);denied(demo,'staff/players/list');denied(owner,'staff/overview');denied(owner,'staff/unlock',secret='admin123');go(owner,'staff/unlock',secret=os.environ['RR_OWNER_SECRET']);assert go(owner,'staff/overview')['role']=='Owner'
go(owner,'staff/roles/update',id=mid,role='Moderator',reason='staff test');go(owner,'staff/roles/update',id=qid,role='Question Manager',reason='staff test');assert go(mod,'staff/overview')['role']=='Moderator';denied(mod,'staff/roles/list');denied(mod,'staff/questions/list');denied(qm,'staff/players/list');denied(owner,'queue')
assert go(owner,'staff/players/list',q='regular@example.test')['rows'][0]['id']==aid
go(mod,'staff/players/update',id=aid,action='title',value='Founder',reason='staff test');assert go(a,'session')['user']['title']=='Founder';denied(mod,'staff/players/update',id=aid,action='elo',value=2500,reason='staff test');go(owner,'staff/players/update',id=aid,action='elo',value=1400,reason='staff test');assert go(a,'session')['user']['elo']==1400
go(mod,'staff/players/update',id=aid,action='ranked',value=5,reason='staff test');denied(a,'queue');go(mod,'staff/players/update',id=aid,action='ranked',value=0,reason='staff test')
theme={'name':'Test theme','name_sr':'Test tema','locale':'en','answers':{'test':1,'sample':4},'aliases':{'tester':'test'},'autocorrect_exceptions':['tset']};go(qm,'staff/questions/save',id=-1,theme=theme,reason='staff test');i=len(s.THEMES)-1;assert go(owner,'staff/questions/view',id=i)['theme']['name']=='Test theme';assert s.lookup_detail(s.THEMES[i],'tset')[0] is None;go(qm,'staff/questions/save',id=i,theme=theme,disabled=True,reason='staff test');assert i not in s.pool('en');assert not any('answers' in t for t in go(a,'config')['themes'])
go(owner,'staff/site/save',settings={'registration':False,'announcement_en':'Testing','round_seconds':42},reason='staff test');denied(None,'auth',action='register',name='blocked',email='blocked@example.test',password='long-password');assert go(a,'config')['settings']['announcement_en']=='Testing';go(owner,'staff/site/save',settings={'registration':True},reason='staff test')
go(owner,'staff/seasons/save',settings={'k_factor':48,'top250_games':2,'season_days':45,'reset_percent':25,'rank_thresholds':[0,1200,1400,1600,1800,2000,2300]},reason='staff test');assert s.COMP.settings['k_factor']==48
# official ranked finish + logs, rejected answers
assert go(a,'queue')['status']=='queue';r=go(b,'queue');code=r['code'];assert r['duration']==42
assert go(a,'answer',answer='zzzzzzzzzzzzzzz')['points']==0
for k in range(3):
 r=go(a,'state');go(a,'answer',answer=next(iter(s.THEMES[r['theme']['id']]['answers'])));s.ROOMS[code]['until']=time.time()-.01;go(a,'state');s.ROOMS[code]['until']=time.time()-.01;go(a,'state')
assert go(owner,'staff/matches/view',code=code)['status']=='finished';assert go(qm,'staff/reports/list')['reports'];assert go(owner,'staff/audit/list')['rows']
go(a,'leave');go(b,'leave');cl=go(a,'clan',action='create',name='Test Clan',tag='TC')['clan'];go(owner,'staff/clans/update',id=cl['id'],action='verified',value='true',reason='staff test');assert go(a,'clanboard')['clans'][0]['verified']==1
# tournament host, cancel no rating, then ban/unban and lock
r=go(owner,'staff/matches/tournament',host=aid,locale='en',capacity=128,reason='staff test');assert go(a,'state')['capacity']==128;go(owner,'staff/matches/cancel',id=r['code'],reason='staff test');go(a,'leave');go(mod,'staff/players/update',id=aid,action='ban',value=-1,reason='staff test');denied(None,'auth',action='login',email='regular@example.test',password='long-password-test');go(mod,'staff/players/update',id=aid,action='ban',value=0,reason='staff test');assert go(None,'auth',action='login',email='regular@example.test',password='long-password-test')['user']['id']==aid
go(owner,'staff/lock');denied(owner,'staff/audit/list')
print('Staff separation, role permissions, edits, bans, question validation, live configuration, match history, rejected answers, clan management, tournament capacity, audit and owner lock passed.')

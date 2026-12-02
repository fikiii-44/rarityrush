import os,tempfile,time
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
import server as s
from expansion import MODES

def go(t,p,**d):
 try:r=s.api('/'+p,d,t);s.DB.commit();return r
 except Exception:s.DB.rollback();raise

def reg(name,pw='private-password-321'):
 return go(None,'auth',action='register',name=name,email=name+'@example.test',password=pw)['token']
def x(t,p,**d):return go(t,'expansion/'+p,**d)
def denied(t,p,**d):
 try:x(t,p,**d)
 except ValueError:return
 raise AssertionError('Unauthorized '+p)
a,b,c,owner,demo=[reg(i,'admin123' if i=='demo' else 'private-password-321') for i in ['alpha','bravo','charlie','owner','demo']]
ids=[s.SESS[t] for t in (a,b,c,owner,demo)];u=ids[0]
assert x(a,'catalog')['modes'];go(owner,'staff/unlock',secret=s.STAFF.setup_code)
assert x(owner,'staff/overview')['performance'];denied(demo,'staff/overview');denied(a,'staff/event',title='No',metric='km',goal=10,end='2099-01-01',reason='test')
x(owner,'staff/event',title='Global trip',metric='answers',goal=100,end='2099-01-01',reason='test event')
for mode in sorted(MODES):
 st=x(a,'start',mode=mode,lang='sr');assert st['status']=='playing';r=s.EXP.runs[u];assert 'correct' not in st['q'];assert 'theme' not in st['q']
 if mode=='abilities':x(a,'ability',ability='freeze');denied(a,'ability',ability='freeze');x(a,'ability',ability='double')
 q=r['q'];answer=q.get('correct') or next(iter(s.THEMES[q['theme']]['answers']));st=x(a,'answer',round=r['round'],answer=answer);assert st['last'] is not None
 if r['status']=='break':r['until']=time.time()-1;st=x(a,'state');assert st['status'] in ('playing','finished')
 s.EXP.finish(u,r);s.DB.commit()
 assert x(a,'profile')['games']>=1
print('All twelve arcade modes, server-side answer validation, time transitions and progression passed.')
p=x(a,'profile');assert p['xp']>0;assert x(a,'catalog')['event']['progress']>0
x(a,'profile/save',public=True,nation='RS',banner='forest');assert x(b,'profile',id=u)['name']=='alpha';assert x(a,'nations')['rows'][0]['country']=='RS';x(a,'profile/save',public=False);denied(b,'profile',id=u)
assert x(a,'year')['games']==len(MODES)
x(a,'friends/action',action='request',name='bravo');assert x(b,'friends')['rows'][0]['incoming'];x(b,'friends/action',action='accept',id=u);assert x(a,'friends')['rows'][0]['status']=='accepted';x(b,'friends/action',action='block',id=u);assert not x(a,'friends')['rows']
x(a,'workshop/submit',name='Example tools',answers='hammer|1\nspanner|2\nchisel|3\nfile|4\nsaw|2');row=x(owner,'staff/overview')['workshop'][0];before=len(s.THEMES);x(owner,'staff/workshop/review',id=row['id'],approve=True,reason='verified answers');assert len(s.THEMES)==before+1;assert 'answers' not in x(b,'workshop')['rows'][0]['payload'];x(owner,'staff/cosmetic',name='Green banner',color='#12aa23',kind='banner',xp=0,reason='new cosmetic');x(owner,'staff/home',modes=['atlas','frequency'],reason='feature modes');assert x(a,'catalog')['home']==['atlas','frequency']
# Use users not blocked with each other for undercover
x(b,'friends/action',action='unblock',id=u)
st=x(a,'undercover/create');code=st['code'];x(b,'undercover/join',code=code);x(c,'undercover/join',code=code);x(a,'undercover/start');assert x(b,'undercover/state')['category'];
for t in (a,b,c):x(t,'undercover/clue',index=1)
for i,t in enumerate((a,b,c)):st=x(t,'undercover/state');assert st['status']=='vote';x(t,'undercover/vote',id=ids[(i+1)%3])
assert x(a,'undercover/state')['status']=='finished'
# tournament room listing + clan listing
cl=go(a,'clan',action='create',name='Alpha Club',tag='ALP')['clan'];x(a,'recruit/set',enabled=True);assert x(b,'recruit')['rows'][0]['tag']=='ALP';t=x(a,'tournaments/create',capacity=4,name='Spring Cup');assert x(b,'tournaments')['rows'][0]['code']==t['room']['code'];go(a,'leave')
# Actual finished room increments persistent XP. Test users excluded.
before=x(a,'profile')['games'];st=go(a,'solo',rounds=1);r=s.ROOMS[s.ACTIVE[u]];word=next(iter(s.THEMES[r['themes'][0]]['answers']));go(a,'answer',round=1,code=r['code'],answer=word);r['until']=time.time()-1;go(a,'state');r['until']=time.time()-1;go(a,'state');assert x(a,'profile')['games']==before+1;denied(demo,'profile');
print('Profiles, privacy, friends, workshop, community events, cosmetics, nations, recruitment, tournaments, undercover and existing game progression passed.')

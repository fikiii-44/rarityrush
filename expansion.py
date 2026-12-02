"""Expansion: server-authoritative arcade and persistent player/community data."""
import time, datetime, json, random, secrets, re, math
from urllib.parse import quote

MAPS=[(1740,'Europe 1740 blank.png'),(1890,'Blank map of Europe 1890.svg'),(1993,'BlankMap-World-1993.png'),(2000,'BlankMap-World-2000.png'),(2005,'BlankMap-World-2005.png'),(2022,'Blank World Map 2022.png'),(2026,'World in 2026.png')]
MUSIC=[('Abbey Road','The Beatles',1969),('Thriller','Michael Jackson',1982),('Purple Rain','Prince',1984),('Nevermind','Nirvana',1991),('OK Computer','Radiohead',1997),('Discovery','Daft Punk',2001),('American Idiot','Green Day',2004),('21','Adele',2011),('Random Access Memories','Daft Punk',2013),('1989','Taylor Swift',2014),('Lemonade','Beyoncé',2016),('After Hours','The Weeknd',2020),('Future Nostalgia','Dua Lipa',2020),('Back to Black','Amy Winehouse',2006),('The Dark Side of the Moon','Pink Floyd',1973),('Rumours','Fleetwood Mac',1977),('The Joshua Tree','U2',1987),('The Miseducation of Lauryn Hill','Lauryn Hill',1998),('Hybrid Theory','Linkin Park',2000),('A Night at the Opera','Queen',1975),('Hounds of Love','Kate Bush',1985),('Born in the U.S.A.','Bruce Springsteen',1984),('The Fame','Lady Gaga',2008),('25','Adele',2015)]
DECADES=[('The first Moon landing','Prvo sletanje na Mesec',1969),('The fall of the Berlin Wall','Pad Berlinskog zida',1989),('The first iPhone release','Prvi iPhone',2007),('The first public World Wide Web website','Prvi javni veb-sajt',1991),('The first modern Olympic Games','Prve moderne Olimpijske igre',1896),('The opening of the Channel Tunnel','Otvaranje tunela ispod Lamanša',1994),('The first Summer Olympics in Tokyo','Prve Letnje olimpijske igre u Tokiju',1964),('The release of Minecraft 1.0','Izlazak Minecraft 1.0',2011),('The first FIFA World Cup','Prvo Svetsko prvenstvo u fudbalu',1930),('The founding of the United Nations','Osnivanje Ujedinjenih nacija',1945),('The introduction of euro banknotes','Uvođenje evro novčanica',2002),('The first Space Shuttle launch','Prvo lansiranje spejs-šatla',1981),('The first PlayStation release in Japan','Prvi PlayStation u Japanu',1994),('The first YouTube video upload','Prvi video na YouTube-u',2005),('The first commercial compact discs','Prvi komercijalni kompakt-diskovi',1982),('The opening of the Sydney Opera House','Otvaranje opere u Sidneju',1973)]
CARS=[('yugo','Yugo 45',0),('fica','Fića 750',300),('golf','Golf II',1000),('z101','Zastava 101',2200),('w124','Mercedes W124',4000),('e30','BMW E30',7000)]
STOPS=[(0,'Subotica','RS','Palić'),(100,'Novi Sad','RS','Petrovaradinska tvrđava'),(190,'Beograd','RS','Kalemegdan'),(420,'Niš','RS','Niška tvrđava'),(690,'Skoplje','MK','Kameni most'),(880,'Ohrid','MK','Ohridsko jezero'),(1050,'Tirana','AL','Skenderbegov trg'),(1120,'Drač','AL','Drački amfiteatar'),(1250,'Bar','ME','Stari Bar'),(1450,'Kotor','ME','Stari grad Kotor'),(1650,'Dubrovnik','HR','Gradske zidine'),(1850,'Mostar','BA','Stari most'),(2100,'Sarajevo','BA','Baščaršija')]
MODES={'frequency','atlas','overtime','blind','risk','boss','decades','speedrun','higher','tower','endless','abilities'}
NATIONS={'RS':'Serbia','BA':'Bosnia and Herzegovina','ME':'Montenegro','HR':'Croatia','MK':'North Macedonia','SI':'Slovenia','AL':'Albania','GR':'Greece','BG':'Bulgaria','RO':'Romania','HU':'Hungary','DE':'Germany','FR':'France','GB':'United Kingdom','US':'United States','OTHER':'Other'}
BANNERS=['ocean','sunset','forest','midnight','gold']; AVATARS=['compass','mountain','wave','star','bolt','crown']
def day():return datetime.datetime.now(datetime.timezone.utc).date().isoformat()
def uidkey():return secrets.token_hex(12)
def clean(s,n=80):return str(s).strip()[:n]
def iso():return datetime.datetime.now(datetime.timezone.utc).isoformat()
class Expansion:
 def __init__(self,db,g):
  self.db,self.g=db,g;self.runs={};self.started=time.time();self.calls=0;self.last_ms=0;self.errors=0;self.undercover={};self.rematches={}
  for sql in ["CREATE TABLE IF NOT EXISTS rr_x_profiles(uid TEXT PRIMARY KEY, payload TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_runs(id TEXT PRIMARY KEY, uid TEXT NOT NULL, mode TEXT NOT NULL, day TEXT NOT NULL, payload TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_friends(sender TEXT NOT NULL, receiver TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(sender,receiver))","CREATE TABLE IF NOT EXISTS rr_x_blocks(uid TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(uid,target))","CREATE TABLE IF NOT EXISTS rr_x_workshop(id TEXT PRIMARY KEY, uid TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_config(key TEXT PRIMARY KEY, payload TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_recruit(clan TEXT PRIMARY KEY, uid TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_tournaments(id TEXT PRIMARY KEY, uid TEXT NOT NULL, payload TEXT NOT NULL)","CREATE TABLE IF NOT EXISTS rr_x_event_progress(event TEXT NOT NULL, uid TEXT NOT NULL, amount INTEGER NOT NULL, PRIMARY KEY(event,uid))"]:db.execute(sql)
  db.commit()
 def config(self,key,default):
  r=self.db.execute('SELECT payload FROM rr_x_config WHERE key=?',(key,)).fetchone();return json.loads(r['payload']) if r else default
 def put(self,key,value):self.db.execute('INSERT INTO rr_x_config VALUES(?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload',(key,json.dumps(value,ensure_ascii=False)))
 def prof(self,u):
  p={'xp':0,'km':0,'games':0,'answers':0,'rare':0,'mastery':{},'avatar':'compass','banner':'ocean','car':'yugo','nation':'','public':False,'title':'','tower':0,'records':{}}
  r=self.db.execute('SELECT payload FROM rr_x_profiles WHERE uid=?',(u,)).fetchone()
  if r:p.update(json.loads(r['payload']))
  return p
 def save(self,u,p):self.db.execute('INSERT INTO rr_x_profiles VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET payload=excluded.payload',(u,json.dumps(p,ensure_ascii=False)))
 def official(self,u):return bool(u and u.startswith('u') and self.db.execute('SELECT id FROM users WHERE id=?',(u,)).fetchone() and not self.g['is_test'](u) and not self.g['STAFF'].staff_account(u) and not self.g['STAFF'].blocked(u,'ban_until'))
 def require(self,u):
  if not self.official(u):raise ValueError('Sign in with a regular account.')
 def achievements(self,p):return [n for n,yes in [('First expedition',p['km']>0),('Explorer',p['km']>=1000),('Road legend',p['km']>=7000),('Rare collector',p['rare']>=50),('Veteran',p['games']>=100),('Tower climber',p['tower']>=20),('Encyclopedia',p['answers']>=1000)] if yes]
 def public(self,u,own=False):
  p=self.prof(u);a=self.g['player'](u);p['level']=1+p['xp']//100;p['achievements']=self.achievements(p);p['unlocked_cars']=[x[0] for x in CARS if p['km']>=x[2]];p['passport']=sorted({country for km,_,country,_ in STOPS if p['records'].get('journey',0)>=km and p['km']>0});p['landmarks']=[name for km,_,_,name in STOPS if p['records'].get('journey',0)>=km and p['km']>0];p['mastery_badges']=[{'theme':int(k),'count':v} for k,v in p['mastery'].items() if v>=25];p['name']=a['name'];p['elo']=a['elo'];p['wins']=a['wins'];p['ranked_games']=a['games'];p['id']=u
  if not own:p.pop('mastery',None)
  return p
 def record(self,u,mode,score,answers=0,rare=0,km=0,mastery=None,runid=None):
  if not self.official(u):return
  runid=runid or uidkey();r=self.db.execute('SELECT id FROM rr_x_runs WHERE id=?',(runid,)).fetchone()
  if r:return
  p=self.prof(u);p['xp']+=min(500,10+max(0,score)*2);p['games']+=1;p['answers']+=answers;p['rare']+=rare;p['km']+=km;p['records'][mode]=max(km if mode in ('journey','daily','endless') else score,p['records'].get(mode,0));p['records']['journey']=max(km,p['records'].get('journey',0));p['tower']=max(p['tower'],score if mode=='tower' else 0)
  for k,v in (mastery or {}).items():p['mastery'][str(k)]=p['mastery'].get(str(k),0)+v
  self.save(u,p);self.db.execute('INSERT INTO rr_x_runs VALUES(?,?,?,?,?)',(runid,u,mode,day(),json.dumps(dict(score=score,answers=answers,rare=rare,km=km))))
  event=self.config('event',{});metric=event.get('metric');amount={'km':km,'answers':answers,'games':1,'rare':rare}.get(metric,0)
  if event.get('id') and event.get('end','')>=day() and amount:
   self.db.execute('INSERT INTO rr_x_event_progress VALUES(?,?,?) ON CONFLICT(event,uid) DO UPDATE SET amount=rr_x_event_progress.amount+excluded.amount',(event['id'],u,amount))
 def record_room(self,r):
  if r.get('test'):return
  for u,p in r['players'].items():
   ans=p['answers'];m={}
   for a in ans:m[a['themeId']]=m.get(a['themeId'],0)+1
   self.record(u,r['mode'],p['score'],len(ans),sum(a['points']>=4 for a in ans),p.get('distance',0) if r['mode'] in ('journey','daily') else 0,m,r['code']+'-'+u)
 def question(self,r):
  mode=r['mode'];lang=r['lang'];sr=lang=='sr';n=r['round'];q={};g=self.g;themes=g['THEMES'];pool=g['pool'](lang)
  if mode=='atlas':
   year,file=r['deck'][n-1];q={'text':'Koje je godine prikazana mapa?' if sr else 'Which year does this map depict?', 'options':random.sample([x[0] for x in MAPS if x[0]!=year],3)+[year],'map':'https://commons.wikimedia.org/wiki/Special:FilePath/'+quote(file.replace(' ','_')),'source':'https://commons.wikimedia.org/wiki/File:'+quote(file.replace(' ','_')),'correct':str(year)};random.shuffle(q['options'])
  elif mode=='frequency':
   album,artist,year=r['deck'][n-1]
   if n%2:q={'text':('Ko je objavio album ' if sr else 'Who released the album ')+album+'?','options':random.sample(sorted(set(a for _,a,_ in MUSIC if a!=artist)),3)+[artist],'correct':artist}
   else:q={'text':('Koje godine je objavljen album ' if sr else 'What year was this album released? ')+album+' — '+artist,'options':[year-3,year-1,year,year+4],'correct':str(year)}
   random.shuffle(q['options'])
  elif mode=='decades':
   en,ser,year=r['deck'][n-1];dec=year//10*10;q={'text':('U kojoj deceniji? ' if sr else 'Which decade? ')+(ser if sr else en),'options':[dec-20,dec-10,dec,dec+10],'correct':str(dec)};random.shuffle(q['options'])
  elif mode in ('blind','higher'):
   # Use actual observed counts only when a sufficient sample exists; otherwise explicitly compare curated tiers.
   i=random.choice([i for i in pool if len(themes[i]['answers'])>=5]);t=themes[i];snap=g['COMP'].snapshot(i);live=snap['total']>=100 and snap['users']>=10
   items=list(t['answers']);value=lambda w:snap['counts'].get(w,0) if live else 6-t['answers'][w]
   candidates=[]
   for w in random.sample(items,len(items)):
    if value(w) not in [value(v) for v in candidates]:candidates.append(w)
   count=3 if mode=='blind' else 2
   if len(candidates)<count:
    live=False;value=lambda w:6-t['answers'][w];candidates=[]
    for w in random.sample(items,len(items)):
     if value(w) not in [value(v) for v in candidates]:candidates.append(w)
   if len(candidates)<count:return self.question_word(r)
   words=candidates[:count];labels={str(j):t.get('answers_sr',{}).get(w,w) if sr else w for j,w in enumerate(words)};ordered=sorted(range(count),key=lambda j:-value(words[j]));q={'text':t.get('name_sr',t['name']) if sr else t['name'],'options':[{'id':str(j),'label':labels[str(j)]} for j in range(count)],'order':mode=='blind','correct':','.join(map(str,ordered)) if mode=='blind' else str(ordered[0]),'basis':'live' if live else 'curated'}
  else:return self.question_word(r)
  r['q']=q;return q
 def question_word(self,r):
  g=self.g;lang=r['lang'];pool=g['pool'](lang);i=random.choice(pool);t=g['THEMES'][i];mode=r['mode'];event=None
  if mode=='endless' and r['round']%4==0:
   event=['kafana','repair','ferry'][(r['round']//4-1)%3];wanted={'kafana':['food','meal','jela','hrana','kuhinj'],'repair':['car','automobil','alat','tool'],'ferry':['sea','water','reke','obal','geograph']}[event];options=[j for j in pool if any(w in g['THEMES'][j]['name'].lower() for w in wanted)];i=random.choice(options or pool);t=g['THEMES'][i]
  r['q']={'text':t.get('name_sr',t['name']) if lang=='sr' else t['name'],'theme':i,'event':event};return r['q']
 def duration(self,r):return 60 if r['mode'] in ('overtime','speedrun') else 25
 def start(self,u,d):
  mode=d.get('mode');lang=self.g['lang_of'](d)
  if mode not in MODES:raise ValueError('Unknown arcade mode.')
  self.g['idle'](u)
  for key,run in list(self.runs.items()):
   if time.time()-run['created']>7200:self.runs.pop(key,None)
  if self.g['STAFF'].settings['maintenance'] and not self.g['STAFF'].staff_account(u):raise ValueError('Maintenance in progress.')
  if mode in self.g['STAFF'].settings['disabled_modes']:raise ValueError('Mode disabled.')
  r={'id':uidkey(),'mode':mode,'lang':lang,'round':1,'score':0,'km':0,'fuel':3,'hp':100,'answers':0,'rare':0,'mastery':{},'used':[],'ability_used':[],'mult':False,'status':'playing','created':time.time(),'last':None,'until':time.time()+ (60 if mode in ('overtime','speedrun') else 25),'risk':2 if d.get('hard') else 1}
  if mode in ('atlas','frequency','decades'):r['deck']=random.sample({'atlas':MAPS,'frequency':MUSIC,'decades':DECADES}[mode],5)
  self.runs[u]=r;self.question(r);return self.view(u)
 def finish(self,u,r):
  if r['status']=='finished':return
  r['status']='finished';r['until']=0
  self.record(u,r['mode'],r['score'],r['answers'],r['rare'],r['km'],r['mastery'],r['id'])
 def tick(self,u,r):
  if r['status']=='playing' and (time.time()>=r['until'] or time.time()-r['created']>3600):
   if r['mode'] in ('overtime','speedrun'):self.finish(u,r)
   else:self.resolve(u,r,'',timeout=True)
  elif r['status']=='break' and time.time()>=r['until']:self.next(u,r)
 def next(self,u,r):
  if r['status']!='break':return
  if r.get('done'):self.finish(u,r);return
  r['round']+=1;r['status']='playing';r['until']=time.time()+25;r['used']=[];self.question(r)
 def resolve(self,u,r,raw,timeout=False):
  mode=r['mode'];q=r['q'];points=0;word=None;correct=False
  if 'correct' in q:correct=str(raw)==q['correct'];points=5 if correct else 0;word=q['correct']
  elif not timeout:
   t=self.g['THEMES'][q['theme']];word,points,_=self.g['lookup_detail'](t,str(raw)[:100]);correct=bool(word)
   if word and word in r['used']:return {'duplicate':True}
   if word and mode in ('overtime','speedrun') and (q['theme'],word) in r.setdefault('seen',set()):return {'duplicate':True}
   if word and mode in ('overtime','speedrun'):r.setdefault('seen',set()).add((q['theme'],word))
   if word:r['used'].append(word);r['mastery'][str(q['theme'])]=r['mastery'].get(str(q['theme']),0)+1
  if correct:r['answers']+=1;r['rare']+=int(points>=4)
  if mode=='risk':points=points*r['risk'] if correct and (r['risk']==1 or points>=3) else 0;correct=bool(points)
  if r['mult'] and correct:points*=2;r['mult']=False
  if mode=='tower':r['score']+=int(correct);r['done']=not correct or r['round']>=100
  else:r['score']+=points
  if mode=='boss':r['hp']=max(0,r['hp']-points*5);r['done']=r['hp']==0 or r['round']>=12
  elif mode=='endless':
   if correct:r['km']+=self.g['DIST'][min(points,5)]
   else:r['fuel']-=1
   r['done']=r['fuel']<=0 or r['round']>=100
  elif mode not in ('tower','overtime','speedrun'):r['done']=r['round']>= (5 if mode in ('atlas','frequency','decades','blind','higher') else 8)
  if mode=='overtime' and correct:r['until']=min(r['until']+points*2,time.time()+90)
  r['last']={'correct':correct,'answer':word,'points':points,'timeout':timeout,'source':q.get('source'),'basis':q.get('basis'),'order_answer':[q['options'][int(i)]['label'] for i in q['correct'].split(',')] if q.get('order') else None}
  if mode in ('overtime','speedrun'):
   if mode=='speedrun' and r['score']>=100:r['elapsed']=round(time.time()-r['created'],2);self.finish(u,r)
   elif correct:r['round']+=1;self.question(r);r['used']=[]
  else:r['status']='break';r['until']=time.time()+2.5
  return {}
 def view(self,u):
  r=self.runs.get(u)
  if not r:return {'status':'none'}
  self.tick(u,r);q={k:v for k,v in r['q'].items() if k not in ('correct','source','theme')}
  # Maps deliberately expose source URLs; Atlas is an unrated practice mode.
  return {k:v for k,v in r.items() if k in ('id','mode','lang','round','score','km','fuel','hp','status','last','ability_used','risk','elapsed')}|{'remaining':max(0,r['until']-time.time()),'q':q}
 def find_user(self,name):
  row=self.db.execute('SELECT id FROM users WHERE lower(name)=lower(?) AND test_account=0',(clean(name,20),)).fetchone()
  if not row or not self.official(row['id']):raise ValueError('Player not found.')
  return row['id']
 def blocked(self,a,b):return bool(self.db.execute('SELECT 1 FROM rr_x_blocks WHERE (uid=? AND target=?) OR (uid=? AND target=?)',(a,b,b,a)).fetchone())
 def friends(self,u):
  rows=[]
  for x in self.db.execute('SELECT * FROM rr_x_friends WHERE sender=? OR receiver=?',(u,u)):
   other=x['receiver'] if x['sender']==u else x['sender']
   if not self.blocked(u,other) and self.official(other):rows.append({'id':other,'name':self.g['player'](other)['name'],'status':x['status'],'incoming':x['receiver']==u})
  return rows
 def event(self):
  e=self.config('event',{});return e|{'progress':self.db.execute('SELECT COALESCE(SUM(amount),0) AS n FROM rr_x_event_progress WHERE event=?',(e.get('id',''),)).fetchone()['n']}
 def staff(self,path,d,u,token):
  S=self.g['STAFF'];permission='questions' if path.startswith('workshop') else 'site';S.permit(u,token,permission)
  if path=='overview':
   return {'event':self.event(),'home':self.config('home',[]),'cosmetics':self.config('cosmetics',[]),'performance':{'uptime_seconds':int(time.time()-self.started),'requests':self.calls,'last_request_ms':round(self.last_ms,2),'errors':self.errors,'database':'PostgreSQL' if self.db.pg else 'SQLite','active_arcade':sum(r['status']!='finished' for r in self.runs.values())},'workshop':[dict(x,payload=json.loads(x['payload'])) for x in self.db.execute("SELECT id,uid,status,payload FROM rr_x_workshop WHERE status='pending' LIMIT 100")] if S.current(u,token) in ('Owner','Administrator','Question Manager') else []}
  reason=clean(d.get('reason',''),500)
  if len(reason)<3:raise ValueError('Enter an audit reason.')
  if path=='event':
   metric=d.get('metric');goal=int(d.get('goal',0));end=clean(d.get('end'),10);datetime.date.fromisoformat(end)
   if metric not in ('km','answers','games','rare') or not 1<=goal<=100000000 or end<day():raise ValueError('Invalid challenge.')
   self.put('event',dict(id=uidkey(),title=clean(d.get('title')),metric=metric,goal=goal,end=end))
  elif path=='home':
   keys=d.get('modes');
   if not isinstance(keys,list) or len(keys)>20 or any(k not in MODES for k in keys):raise ValueError('Invalid featured modes.')
   self.put('home',list(dict.fromkeys(keys)))
  elif path=='cosmetic':
   name=clean(d.get('name'),24);color=clean(d.get('color'),7);kind=d.get('kind');xp=int(d.get('xp',0));
   if not name or not re.fullmatch('#[0-9a-fA-F]{6}',color) or kind not in ('banner','title') or not 0<=xp<=100000:raise ValueError('Invalid cosmetic.')
   rows=self.config('cosmetics',[])
   if len(rows)>=50:raise ValueError('Cosmetic limit reached.')
   rows.append(dict(id=uidkey(),name=name,color=color,kind=kind,xp=xp));self.put('cosmetics',rows)
  elif path=='workshop/review':
   S.permit(u,token,'questions');rid=clean(d.get('id'),32);row=self.db.execute('SELECT * FROM rr_x_workshop WHERE id=? AND status=?',(rid,'pending')).fetchone()
   if not row:raise ValueError('Submission not found.')
   approve=bool(d.get('approve'))
   if approve:
    data=json.loads(row['payload']);S.theme_save({'id':-1,'theme':data})
   self.db.execute('UPDATE rr_x_workshop SET status=? WHERE id=?',('approved' if approve else 'rejected',rid))
  else:raise ValueError('Unknown staff action.')
  S.audit(u,'expansion/'+path,'expansion',reason);return {'ok':True}
 def api(self,path,d,u,token):
  start=time.perf_counter();self.calls+=1
  try:return self.dispatch(path,d,u,token)
  except Exception:self.errors+=1;raise
  finally:self.last_ms=(time.perf_counter()-start)*1000
 def dispatch(self,path,d,u,token):
  if path.startswith('staff/'):return self.staff(path[6:],d,u,token)
  if path=='catalog':return {'modes':sorted(MODES),'cars':CARS,'stops':STOPS,'avatars':AVATARS,'banners':BANNERS,'nations':NATIONS,'event':self.event(),'home':self.config('home',[]),'cosmetics':self.config('cosmetics',[])}
  if not u:raise ValueError('Reconnect to server.')
  if path.startswith('undercover/'):return self.under(u,path[11:],d)
  if path=='start':return self.start(u,d)
  if path=='state':return self.view(u)
  if path=='leave':self.runs.pop(u,None);return {'ok':True}
  if path in ('answer','next','ability'):
   r=self.runs.get(u)
   if not r:raise ValueError('Start a game first.')
   self.tick(u,r)
   if path=='next':self.next(u,r)
   elif path=='answer':
    if r['status']!='playing' or d.get('round')!=r['round']:return self.view(u)
    raw=clean(d.get('answer'),100)
    if raw:self.resolve(u,r,raw)
   else:
    ability=d.get('ability')
    if r['mode']!='abilities' or r['status']!='playing' or ability in r['ability_used'] or len(r['ability_used'])>=3 or ability not in ('freeze','double','reroll'):raise ValueError('Ability unavailable.')
    r['ability_used'].append(ability)
    if ability=='freeze':r['until']+=5
    elif ability=='double':r['mult']=True
    else:r['round']+=1;self.question(r)
   return self.view(u)
  if path=='profile':
   target=d.get('id') or u
   if d.get('name'):target=self.find_user(d['name'])
   if target!=u and (not self.official(target) or self.blocked(u,target) or not self.prof(target)['public']):raise ValueError('Profile is private.')
   if target==u:self.require(u)
   return self.public(target,target==u)
  if path=='answerday':
   # Publish yesterday's aggregate, never today's live answer pool or player identity.
   prev=(datetime.date.fromisoformat(day())-datetime.timedelta(days=1)).isoformat();rows=self.db.execute('SELECT theme,word,COUNT(*) AS n FROM rr_observations o JOIN users u ON u.id=o.uid WHERE day=? AND u.test_account=0 GROUP BY theme,word ORDER BY n,theme,word LIMIT 30',(prev,)).fetchall()
   if not rows:return {'day':prev,'answer':None}
   row=rows[0];t=self.g['THEMES'][row['theme']];return {'day':prev,'answer':row['word'],'theme':t['name'],'theme_sr':t.get('name_sr',t['name']),'word_sr':t.get('answers_sr',{}).get(row['word'],row['word']),'count':row['n']}
  if path=='nations':
   rows={}
   for x in self.db.execute('SELECT p.uid,p.payload FROM rr_x_profiles p JOIN users u ON u.id=p.uid WHERE u.test_account=0'):
    p=json.loads(x['payload']);n=p.get('nation')
    if n in NATIONS and self.official(x['uid']):
     v=rows.setdefault(n,{'country':n,'name':NATIONS[n],'players':0,'score':0});v['players']+=1;v['score']+=p.get('xp',0)
   return {'rows':sorted(rows.values(),key=lambda x:-x['score'])}
  self.require(u)
  if path=='profile/save':
   p=self.prof(u)
   for key,allowed in [('avatar',AVATARS),('banner',BANNERS),('car',[c[0] for c in CARS if p['km']>=c[2]]),('nation',['']+list(NATIONS)),('title',['']+self.achievements(p))]:
    if key in d:
     custom=[x['id'] for x in self.config('cosmetics',[]) if x['kind']==key and p['xp']>=x['xp']]
     if d[key] not in allowed+custom:raise ValueError('Cosmetic is locked or invalid.')
     p[key]=d[key]
   if 'public' in d:p['public']=d['public'] is True
   self.save(u,p);return self.public(u,True)
  if path=='year':
   year=str(datetime.date.today().year);out={'year':year,'games':0,'answers':0,'rare':0,'km':0,'modes':{}}
   for row in self.db.execute('SELECT mode,payload FROM rr_x_runs WHERE uid=? AND day>=? AND day<?',(u,year+'-01-01',str(int(year)+1)+'-01-01')):
    p=json.loads(row['payload']);out['games']+=1;out['modes'][row['mode']]=out['modes'].get(row['mode'],0)+1
    for k in ('answers','rare','km'):out[k]+=p.get(k,0)
   return out
  if path=='friends':return {'rows':self.friends(u)}
  if path=='friends/action':
   action=d.get('action');other=d.get('id') or self.find_user(d.get('name',''))
   if other==u or not self.official(other):raise ValueError('Invalid player.')
   if action=='block':self.db.execute('INSERT INTO rr_x_blocks VALUES(?,?) ON CONFLICT(uid,target) DO NOTHING',(u,other))
   elif action=='unblock':self.db.execute('DELETE FROM rr_x_blocks WHERE uid=? AND target=?',(u,other));return {'rows':self.friends(u)}
   elif self.blocked(u,other):raise ValueError('Player unavailable.')
   if action=='request':
    if len(self.friends(u))>=100:raise ValueError('Friend limit reached.')
    exists=self.db.execute('SELECT 1 FROM rr_x_friends WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)',(u,other,other,u)).fetchone()
    if not exists:self.db.execute('INSERT INTO rr_x_friends VALUES(?,?,?)',(u,other,'pending'))
   elif action=='accept':self.db.execute('UPDATE rr_x_friends SET status=? WHERE sender=? AND receiver=? AND status=?',('accepted',other,u,'pending'))
   elif action in ('remove','block'):self.db.execute('DELETE FROM rr_x_friends WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)',(u,other,other,u))
   else:raise ValueError('Invalid action.')
   return {'rows':self.friends(u)}
  if path=='workshop':return {'rows':[{'id':x['id'],'status':x['status'],'payload':{'name':json.loads(x['payload'])['name']}} for x in self.db.execute("SELECT id,status,payload FROM rr_x_workshop WHERE uid=? OR status='approved' ORDER BY id LIMIT 100",(u,))]}
  if path=='workshop/submit':
   if self.db.execute("SELECT COUNT(*) AS n FROM rr_x_workshop WHERE uid=? AND status='pending'",(u,)).fetchone()['n']>=5:raise ValueError('Five submissions are already pending review.')
   name=clean(d.get('name'),100);lines=str(d.get('answers','')).splitlines();ans={}
   for line in lines[:60]:
    w,sep,p=line.rpartition('|');w=clean(w if sep else line,80);n=int(p) if sep else 1
    if w and 1<=n<=5:ans[w]=n
   if len(name)<3 or not 5<=len(ans)<=60:raise ValueError('Provide a category and 5–60 answers.')
   data={'name':name,'name_sr':name,'locale':self.g['lang_of'](d),'icon':'themes','answers':ans,'aliases':{},'answers_sr':{}}
   self.db.execute('INSERT INTO rr_x_workshop VALUES(?,?,?,?)',(uidkey(),u,'pending',json.dumps(data,ensure_ascii=False)));return {'ok':True}
  if path=='recruit':
   return {'rows':[dict(x) for x in self.db.execute('SELECT c.id,c.name,c.tag,u.name AS leader FROM rr_x_recruit r JOIN rr_clans c ON c.id=r.clan JOIN users u ON u.id=c.owner WHERE c.owner=r.uid AND u.test_account=0 LIMIT 100')]}
  if path=='recruit/set':
   c=self.g['COMP'].clan(u)
   if not c or not c['owner']:raise ValueError('Clan leader only.')
   if d.get('enabled'):self.db.execute('INSERT INTO rr_x_recruit VALUES(?,?) ON CONFLICT(clan) DO UPDATE SET uid=excluded.uid',(c['id'],u))
   else:self.db.execute('DELETE FROM rr_x_recruit WHERE clan=?',(c['id'],))
   return {'ok':True}
  if path=='tournaments':return {'rows':[p for x in self.db.execute('SELECT payload FROM rr_x_tournaments ORDER BY id DESC LIMIT 100') if (p:=json.loads(x['payload']))['code'] in self.g['ROOMS'] and self.g['ROOMS'][p['code']]['status']=='lobby']}
  if path=='tournaments/create':
   self.g['idle'](u);capacity=int(d.get('capacity',4));lang=self.g['lang_of'](d)
   if capacity not in (4,8,16,32):raise ValueError('Choose 4, 8, 16 or 32 players.')
   if any(r['host']==u and r['status']=='lobby' for r in self.g['ROOMS'].values()):raise ValueError('Close the existing room first.')
   self.g['detach'](u);r=self.g['newroom'](u,'cup',3,lang);r['capacity']=capacity;r['official_tournament']=True
   payload={'id':uidkey(),'name':clean(d.get('name'),50) or 'Community Cup','capacity':capacity,'code':r['code'],'host':self.g['player'](u)['name'],'lang':lang,'created':day()};self.db.execute('INSERT INTO rr_x_tournaments VALUES(?,?,?)',(payload['id'],u,json.dumps(payload)));return {'room':self.g['state'](r,u,token)}
  if path=='rematch':
   r=self.g['ROOMS'].get(self.g['ACTIVE'].get(u))
   if not r or r['status']!='finished' or len(r['players'])!=2 or r['mode'] not in ('party','ranked') or r.get('test'):raise ValueError('A completed two-player match is required.')
   other=next(k for k in r['players'] if k!=u)
   if not self.official(other) or self.blocked(u,other):raise ValueError('Opponent unavailable.')
   key=r['code'];m=self.rematches.setdefault(key,set());m.add(u)
   if other in m:
    if any(self.g['ACTIVE'].get(p)!=key for p in r['players']):raise ValueError('Opponent already left the match.')
    for p in r['players']:self.g['detach'](p)
    nr=self.g['newroom'](u,'party',r['rounds'],r['lang']);self.g['join'](nr,other);self.g['start'](nr);self.rematches.pop(key,None);return {'room':self.g['state'](nr,u,token)}
   return {'waiting':True}
  raise ValueError('Unknown expansion action.')

 def under(self,u,action,d):
  self.require(u)
  now=time.time()
  for code,room in list(self.undercover.items()):
   if now-room['created']>3600:self.undercover.pop(code,None)
  r=next((r for r in self.undercover.values() if u in r['players']),None)
  if action in ('create','join'):
   self.g['idle'](u)
   if r and r['status'] in ('clue','vote'):raise ValueError('Finish the existing game first.')
   if r:r['players'].pop(u,None)
   if action=='create':
    code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
    while code in self.undercover:code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
    r={'code':code,'host':u,'players':{},'status':'lobby','lang':self.g['lang_of'](d),'created':now};self.undercover[code]=r
   else:
    r=self.undercover.get(str(d.get('code','')).strip().upper())
    if not r or r['status']!='lobby' or len(r['players'])>=8:raise ValueError('Room unavailable.')
    if any(self.blocked(u,v) for v in r['players']):raise ValueError('Room unavailable.')
   r['players'][u]={}
  elif not r:raise ValueError('Join a room first.')
  elif action=='leave':
   r['players'].pop(u,None)
   if not r['players']:self.undercover.pop(r['code'],None)
   elif r['status']!='lobby':r['status']='finished';r['result']='Game ended: player left.'
   elif r['host']==u:r['host']=next(iter(r['players']))
   return {'ok':True}
  elif action=='start':
   if r['host']!=u or r['status']!='lobby' or len(r['players'])<3:raise ValueError('Host requires at least three players.')
   # Closely related categories, with shared plausible clues. Clues are preset.
   pairs=[(('Fruit','Voće'),('Vegetables','Povrće'),['apple','carrot','pear','tomato','cucumber','lemon'],['jabuka','šargarepa','kruška','paradajz','krastavac','limun']),(('Ocean animals','Morske životinje'),('Freshwater animals','Slatkovodne životinje'),['salmon','crab','frog','trout','eel','turtle'],['losos','rak','žaba','pastrmka','jegulja','kornjača']),(('String instruments','Žičani instrumenti'),('Keyboard instruments','Instrumenti sa dirkama'),['piano','guitar','harp','organ','violin','synthesizer'],['klavir','gitara','harfa','orgulje','violina','sintisajzer']),(('Mountain sports','Planinski sportovi'),('Winter sports','Zimski sportovi'),['skiing','hiking','skating','climbing','snowboarding','cycling'],['skijanje','pešačenje','klizanje','penjanje','snoubord','biciklizam'])]
   a,b,en,sr=random.choice(pairs);r.update(status='clue',under=random.choice(list(r['players'])),categories=(a,b),choices=sr if r['lang']=='sr' else en,until=now+40)
  if r['status']=='clue' and (now>=r['until'] or all('clue' in p for p in r['players'].values())):r['status']='vote';r['until']=now+40
  if r['status']=='vote' and (now>=r['until'] or all('vote' in p for p in r['players'].values())):
   totals={v:sum(p.get('vote')==v for p in r['players'].values()) for v in r['players']};maxv=max(totals.values());leaders=[v for v,n in totals.items() if n==maxv];r['result']='Group wins' if leaders==[r.get('under')] else 'Undercover wins';r['status']='finished'
  if action=='clue':
   idx=d.get('index');p=r['players'][u]
   if r['status']!='clue' or 'clue' in p or type(idx)!=int or not 0<=idx<len(r['choices']):raise ValueError('Clue unavailable.')
   p['clue']=r['choices'][idx]
  elif action=='vote':
   target=d.get('id');p=r['players'][u]
   if r['status']!='vote' or 'vote' in p or target==u or target not in r['players']:raise ValueError('Invalid vote.')
   p['vote']=target
  lang=1 if r['lang']=='sr' else 0;phase=r['status'];me=r['players'][u]
  out={'code':r['code'],'status':phase,'host':r['host']==u,'players':[dict(id=v,name=self.g['player'](v)['name'],me=v==u,ready=('clue' in p if phase=='clue' else 'vote' in p),clue=p.get('clue') if phase in ('vote','finished') else None) for v,p in r['players'].items()],'mine':('clue' in me if phase=='clue' else 'vote' in me),'remaining':max(0,r.get('until',now)-now)}
  if phase in ('clue','vote'):out['category']=r['categories'][int(r.get('under')==u)][lang];out['choices']=r['choices']
  if phase=='finished':out['result']=r.get('result','Finished');out['undercover']=self.g['player'](r.get('under',u))['name']
  return out

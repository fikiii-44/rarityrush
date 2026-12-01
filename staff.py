"""Persistent staff management. Public sandbox password grants no staff privileges."""
import os, json, time, datetime, secrets, hmac, re

ROLES={'Owner':{'*'},'Administrator':{'players','matches','questions','seasons','clans','site','reports'},'Developer':{'matches','site','reports'},'Moderator':{'players','matches','reports'},'Question Manager':{'questions','reports'},'Support':{'reports'}}
DEFAULT={'maintenance':False,'registration':True,'announcement_en':'','announcement_sr':'','disabled_modes':[],'season_days':60,'k_factor':32,'reset_percent':50,'top250_games':5,'background':'ocean','distance':[0,5,15,35,80,150],'daily_en':[],'daily_sr':[],'event_multiplier':1,'event_name':'','round_seconds':30,'journey_seconds':25,'route':[],'translations':{},'rank_icons':{},'rank_thresholds':[0,1100,1250,1450,1650,1900,2200],'season_reward':''}
class Staff:
 def __init__(self,db,g):
  self.db,self.g=db,g;self.sessions={};self.locked=set();self.seen={};self.settings=dict(DEFAULT)
  self.owner_email=os.environ.get('RR_OWNER_EMAIL','').strip().lower();self.owner_secret=os.environ.get('RR_OWNER_SECRET','');self.enabled=bool(self.owner_email and len(self.owner_secret)>=20 and self.owner_secret!='admin123')
  for sql in [
   'CREATE TABLE IF NOT EXISTS rr_staff_daily(day TEXT NOT NULL, lang TEXT NOT NULL, themes TEXT NOT NULL, PRIMARY KEY(day,lang))',
   'CREATE TABLE IF NOT EXISTS rr_staff_roles(uid TEXT PRIMARY KEY, role TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_owner_setup(slot INTEGER PRIMARY KEY, uid TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_players(uid TEXT PRIMARY KEY, ban_until BIGINT NOT NULL DEFAULT 0, ranked_until BIGINT NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT \'\', title TEXT NOT NULL DEFAULT \'\', created BIGINT NOT NULL DEFAULT 0)',
   'CREATE TABLE IF NOT EXISTS rr_staff_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_audit(id TEXT PRIMARY KEY, ts BIGINT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_themes(id INTEGER PRIMARY KEY, payload TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0)',
   'CREATE TABLE IF NOT EXISTS rr_staff_reports(id TEXT PRIMARY KEY, ts BIGINT NOT NULL, uid TEXT NOT NULL, theme INTEGER NOT NULL, answer TEXT NOT NULL, status TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_matches(code TEXT PRIMARY KEY, ts BIGINT NOT NULL, mode TEXT NOT NULL, payload TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_flags(id TEXT PRIMARY KEY, ts BIGINT NOT NULL, code TEXT NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_activity(bucket BIGINT PRIMARY KEY, online INTEGER NOT NULL, games INTEGER NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_staff_clans(id TEXT PRIMARY KEY, verified INTEGER NOT NULL DEFAULT 0, reward TEXT NOT NULL DEFAULT \'\')',
  ]:db.execute(sql)
  for r in db.execute('SELECT key,value FROM rr_staff_settings'):
   if r['key'] in DEFAULT:self.settings[r['key']]=json.loads(r['value'])
  self.disabled=set();self.blocked_corrections={}
  for r in db.execute('SELECT * FROM rr_staff_themes ORDER BY id'):
   t=json.loads(r['payload']); i=r['id']; arr=g['THEMES']
   if i==len(arr):arr.append(t)
   elif 0<=i<len(arr):arr[i]=t
   if r['disabled']:self.disabled.add(i)
  db.commit()
  self.setup_code=None
  if not self.enabled and not self.claimed_owner():
   self.setup_code=secrets.token_urlsafe(32)
   print('ONE-TIME OWNER SETUP CODE (private): '+self.setup_code,flush=True)
 def claimed_owner(self):
  r=self.db.execute('SELECT uid FROM rr_owner_setup WHERE slot=1').fetchone();return r['uid'] if r else None
 def can_setup(self,uid):
  if self.enabled or not self.setup_code or self.claimed_owner() or not uid:return False
  r=self.db.execute('SELECT test_account FROM users WHERE id=?',(uid,)).fetchone()
  return bool(r and not r['test_account'] and not self.blocked(uid,'ban_until'))
 def role(self,uid):
  r=self.db.execute('SELECT role FROM rr_staff_roles WHERE uid=?',(uid,)).fetchone();return r['role'] if r else None
 def owner_candidate(self,uid):
  if not uid:return False
  r=self.db.execute('SELECT email,test_account FROM users WHERE id=?',(uid,)).fetchone()
  if not r or r['test_account']:return False
  if self.enabled:return (r['email'] or '').lower()==self.owner_email
  return self.claimed_owner()==uid
 def current(self,uid,token):
  if not uid or self.g['is_test'](uid) or self.blocked(uid,'ban_until'):return None
  if self.owner_candidate(uid):
   if self.enabled:return 'Owner' if self.sessions.get(token)==uid else None
   return 'Owner' if token not in self.locked else None
  role=self.role(uid);return role if role in ROLES and role!='Owner' else None
 def staff_account(self,uid):return bool(self.owner_candidate(uid) or self.role(uid))
 def permit(self,uid,token,permission):
  role=self.current(uid,token)
  if not role or not (permission in ROLES[role] or '*' in ROLES[role]):raise ValueError('Staff permission required.')
  return role
 def audit(self,uid,action,target,reason):
  self.db.execute('INSERT INTO rr_staff_audit VALUES(?,?,?,?,?,?)',(secrets.token_hex(12),int(time.time()),uid,action,str(target)[:120],str(reason)[:500]))
 def info(self,uid):
  r=self.db.execute('SELECT * FROM rr_staff_players WHERE uid=?',(uid,)).fetchone();return dict(r) if r else dict(uid=uid,ban_until=0,ranked_until=0,reason='',title='',created=0)
 def ensure(self,uid):self.db.execute('INSERT INTO rr_staff_players(uid,created) VALUES(?,?) ON CONFLICT(uid) DO NOTHING',(uid,int(time.time())))
 def blocked(self,uid,key):return self.info(uid)[key]>time.time()
 def put(self,key,val):
  self.db.execute('INSERT INTO rr_staff_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(val,ensure_ascii=False)));self.settings[key]=val
 def touch(self,uid):
  now=time.time();self.seen={k:v for k,v in self.seen.items() if now-v<300};
  if uid:self.seen[uid]=now
  bucket=int(now)//3600*3600
  if not hasattr(self,'last_bucket') or self.last_bucket!=bucket or now-getattr(self,'last_sample',0)>60:
   self.db.execute('INSERT INTO rr_staff_activity VALUES(?,?,?) ON CONFLICT(bucket) DO UPDATE SET online=CASE WHEN excluded.online>rr_staff_activity.online THEN excluded.online ELSE rr_staff_activity.online END',(bucket,len(self.seen),0));self.last_bucket=bucket;self.last_sample=now
 def record(self,r):
  if r.get('test'):return
  payload={'players':[{'id':u,'name':self.g['player'](u)['name'],'score':p['score'],'delta':p['delta'],'answers':p['answers']} for u,p in r['players'].items()],'themes':r['themes'],'lang':r['lang'],'season':r.get('season'),'status':r['status']}
  self.db.execute('INSERT INTO rr_staff_matches VALUES(?,?,?,?) ON CONFLICT(code) DO NOTHING',(r['code'],int(time.time()),r['mode'],json.dumps(payload,ensure_ascii=False)))
  bucket=int(time.time())//3600*3600;self.db.execute('INSERT INTO rr_staff_activity VALUES(?,?,?) ON CONFLICT(bucket) DO UPDATE SET games=rr_staff_activity.games+1',(bucket,len(self.seen),1))
  if r['mode']=='ranked':
   flags=[]
   if any(abs(p['delta'])>40 for p in r['players'].values()):flags.append('Large rating change')
   if any(p.get('fast_count',0)>=4 for p in r['players'].values()):flags.append('Repeated very fast submissions')
   ids=sorted(r['players']); recent=0
   for x in self.db.execute("SELECT payload FROM rr_staff_matches WHERE mode='ranked' AND ts>? ORDER BY ts DESC LIMIT 500",(int(time.time())-86400,)):
    if sorted(y['id'] for y in json.loads(x['payload'])['players'])==ids:recent+=1
   if recent>=5:flags.append('Repeated opponents within 24 hours')
   for reason in flags:self.db.execute('INSERT INTO rr_staff_flags VALUES(?,?,?,?,?)',(secrets.token_hex(12),int(time.time()),r['code'],reason,'open'))
 def reject(self,uid,theme,answer):
  if not uid.startswith('u') or self.g['is_test'](uid):return
  if self.db.execute('SELECT 1 FROM rr_staff_reports WHERE uid=? AND theme=? AND answer=? AND ts>?',(uid,theme,answer,int(time.time())-86400)).fetchone():return
  if self.db.execute('SELECT COUNT(*) AS n FROM rr_staff_reports WHERE uid=? AND ts>?',(uid,int(time.time())-3600)).fetchone()['n']>=20:return
  self.db.execute('INSERT INTO rr_staff_reports VALUES(?,?,?,?,?,?)',(secrets.token_hex(12),int(time.time()),uid,theme,answer[:100],'open'))
 def daily_selection(self,day,lang,ids):
  r=self.db.execute('SELECT themes FROM rr_staff_daily WHERE day=? AND lang=?',(day,lang)).fetchone()
  if r:return json.loads(r['themes'])
  self.db.execute('INSERT INTO rr_staff_daily VALUES(?,?,?)',(day,lang,json.dumps(ids)));return ids
 def theme_save(self,d):
  arr=self.g['THEMES'];i=int(d.get('id',-1));new=i==-1
  if new:i=len(arr)
  if not 0<=i<=len(arr) or (not new and i==len(arr)):raise ValueError('Invalid category.')
  t=d.get('theme');
  if not isinstance(t,dict):raise ValueError('Category object required.')
  old=arr[i] if not new else {};name=str(t.get('name','')).strip();sr=str(t.get('name_sr',name)).strip();lang=t.get('locale','en');ans=t.get('answers');aliases=t.get('aliases',{});translations=t.get('answers_sr',{});exceptions=t.get('autocorrect_exceptions',[])
  if not name or len(name)>120 or not sr or len(sr)>120 or lang not in ('en','sr') or not isinstance(ans,dict) or not 1<=len(ans)<=500:raise ValueError('Invalid category name, language or answers.')
  if any(not isinstance(w,str) or not w.strip() or len(w)>100 or type(p)!=int or not 1<=p<=5 for w,p in ans.items()):raise ValueError('Answers must map text to integer points 1–5.')
  if not isinstance(aliases,dict) or any(not isinstance(w,str) or len(w)>100 or not isinstance(v,str) or v not in ans for w,v in aliases.items()):raise ValueError('Alias targets must be accepted answers.')
  if not isinstance(translations,dict) or any(w not in ans or not isinstance(v,str) or len(v)>100 for w,v in translations.items()):raise ValueError('Invalid answer translations.')
  if not isinstance(exceptions,list) or any(not isinstance(v,str) or len(v)>100 for v in exceptions):raise ValueError('Invalid autocorrect exceptions.')
  disabled=bool(d.get('disabled'));oldlang=old.get('locale','en')
  if not new and (disabled or oldlang!=lang) and i not in self.disabled and len(self.g['pool'](oldlang))<=40:raise ValueError('Keep at least 40 enabled categories per language.')
  if not new and any(i in json.loads(r['themes']) for r in self.db.execute('SELECT themes FROM rr_staff_daily WHERE day=?',(self.g['datekey'](),))):raise ValueError('Category is in today’s daily challenge. Edit tomorrow.')
  # Protect active rounds from changes to their answer banks.
  if any(r['status'] in ('playing','break','draft','lobby') and (i in r['themes'] or i in r.get('draft_choices',[])) for r in self.g['ROOMS'].values()):raise ValueError('Category is in an active match. Try later.')
  t={'id':i,'name':name,'name_sr':sr,'icon':str(t.get('icon','themes'))[:32],'locale':lang,'answers':ans,'aliases':aliases,'answers_sr':translations,'autocorrect_exceptions':exceptions}
  self.db.execute('INSERT INTO rr_staff_themes VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,disabled=excluded.disabled',(i,json.dumps(t,ensure_ascii=False),int(disabled)))
  if new:arr.append(t)
  else:arr[i]=t
  if disabled:self.disabled.add(i)
  else:self.disabled.discard(i)
  return i
 def api(self,path,d,uid,token):
  g=self.g; db=self.db;now=int(time.time())
  if path=='unlock':
   supplied=str(d.get('secret',''))
   if self.can_setup(uid):
    if not hmac.compare_digest(supplied.encode(),self.setup_code.encode()):raise ValueError('Incorrect setup code.')
    g['idle'](uid)
    if g['COMP'].clan(uid):raise ValueError('Leave your clan before claiming ownership.')
    cur=db.execute('INSERT INTO rr_owner_setup(slot,uid) VALUES(1,?) ON CONFLICT(slot) DO NOTHING',(uid,))
    if cur.rowcount!=1:raise ValueError('Ownership already claimed.')
    self.audit(uid,'owner.claim',uid,'One-time owner setup');db.commit();self.setup_code=None
    for key,v in list(g['SESS'].items()):
     if v==uid and key!=token:g['SESS'].pop(key,None);g['ADMIN_SESS'].discard(key);self.sessions.pop(key,None)
    return {'role':'Owner'}
   if not self.owner_candidate(uid):raise ValueError('Incorrect owner credentials.')
   if self.enabled:valid=hmac.compare_digest(supplied.encode(),self.owner_secret.encode())
   else:
    r=db.execute('SELECT salt,hash FROM users WHERE id=?',(uid,)).fetchone();valid=8<=len(supplied)<=128 and hmac.compare_digest(r['hash'],g['digest'](supplied,r['salt']))
   if not valid:raise ValueError('Incorrect owner credentials.')
   g['idle'](uid);self.sessions[token]=uid;self.locked.discard(token);self.audit(uid,'owner.unlock',uid,'Owner authenticated');return {'role':'Owner'}
  if path=='lock':
   self.sessions.pop(token,None)
   if not self.enabled and self.owner_candidate(uid):self.locked.add(token)
   return {'ok':True}
  role=self.current(uid,token)
  if not role:raise ValueError('Staff permission required.')
  if path=='overview':
   return {'role':role,'permissions':sorted(ROLES[role]),'online':len(self.seen),'active':sum(r['status'] in ('playing','break','draft','lobby') for r in g['ROOMS'].values()),'accounts':db.execute('SELECT COUNT(*) AS n FROM users WHERE test_account=0').fetchone()['n'],'today':db.execute('SELECT COUNT(*) AS n FROM rr_staff_matches WHERE ts>?',(now-now%86400,)).fetchone()['n'],'activity':[dict(r) for r in db.execute('SELECT * FROM rr_staff_activity WHERE bucket>? ORDER BY bucket',(now-86400,))]}
  section=path.split('/')[0];permission={'players':'players','matches':'matches','questions':'questions','seasons':'seasons','clans':'clans','site':'site','reports':'reports','roles':'*','audit':'*'} .get(section)
  if not permission:raise ValueError('Unknown staff action.')
  self.permit(uid,token,permission)
  if path=='players/list':
   q=str(d.get('q',''))[:120];rows=db.execute('SELECT u.id,u.name,u.elo,u.wins,u.games,u.test_account FROM users u WHERE lower(u.name) LIKE lower(?) OR u.id=? OR lower(u.email)=lower(?) ORDER BY u.name LIMIT 100',('%'+q+'%',q,q if role in ('Owner','Administrator') else ''))
   return {'rows':[dict(r,**{k:v for k,v in self.info(r['id']).items() if k!='uid'},role=self.role(r['id']),clan=(g['COMP'].clan(r['id']) or {}).get('tag')) for r in rows]}
  if path=='matches/list':
   return {'active':[{'code':r['code'],'mode':r['mode'],'status':r['status'],'round':r['round']+1,'players':[g['player'](u)['name'] for u in r['players']]} for r in g['ROOMS'].values() if r['status']!='finished'],'history':[dict(r) for r in db.execute('SELECT code,ts,mode FROM rr_staff_matches ORDER BY ts DESC LIMIT 100')]}
  if path=='matches/view':
   code=str(d.get('code',''));r=db.execute('SELECT payload FROM rr_staff_matches WHERE code=?',(code,)).fetchone()
   if r:return json.loads(r['payload'])
   active=g['ROOMS'].get(code)
   if not active:raise ValueError('Match not found.')
   completed=active['round']+int(active['status'] in ('break','finished'));return {'status':active['status'],'players':[{'name':g['player'](u)['name'],'answers':[a for a in p['answers'] if a['round']<=completed]} for u,p in active['players'].items()]}
  if path=='questions/list':
   q=str(d.get('q','')).lower();return {'rows':[{'id':t['id'],'name':t['name'],'name_sr':t.get('name_sr'),'locale':t.get('locale','en'),'count':len(t['answers']),'disabled':t['id'] in self.disabled} for t in g['THEMES'] if q in (t['name']+' '+t.get('name_sr','')).lower() or q==str(t['id'])][:500]}
  if path=='questions/view':
   i=int(d['id']);
   if not 0<=i<len(g['THEMES']):raise ValueError('Invalid category.')
   return {'theme':g['THEMES'][i],'disabled':i in self.disabled,'statistics':g['COMP'].snapshot(i)}
  if path in ('site/view','seasons/view'):return {'settings':self.settings,'season':g['COMP'].season()}
  if path=='clans/list':return {'rows':[dict(r, members=[dict(m) for m in db.execute('SELECT u.id,u.name,u.elo FROM users u JOIN rr_clan_members m ON m.uid=u.id WHERE m.clan=?',(r['id'],))]) for r in db.execute('SELECT c.id,c.name,c.tag,c.owner,COALESCE(p.points,0) AS points,COALESCE(s.verified,0) AS verified,COALESCE(s.reward,\'\') AS reward FROM rr_clans c LEFT JOIN rr_clan_points p ON p.clan=c.id AND p.season=? LEFT JOIN rr_staff_clans s ON s.id=c.id',(g['COMP'].season()['id'],))]}
  if path=='reports/list':return {'reports':[dict(r) for r in db.execute('SELECT theme,answer,status,COUNT(*) AS count,MIN(id) AS id FROM rr_staff_reports GROUP BY theme,answer,status ORDER BY count DESC LIMIT 200')],'flags':[dict(r) for r in db.execute('SELECT * FROM rr_staff_flags ORDER BY ts DESC LIMIT 100')]}
  if path=='roles/list':return {'rows':[dict(r) for r in db.execute('SELECT r.uid,r.role,u.name FROM rr_staff_roles r JOIN users u ON r.uid=u.id')]}
  if path=='audit/list':return {'rows':[dict(r) for r in db.execute('SELECT * FROM rr_staff_audit ORDER BY ts DESC LIMIT 200')]}
  reason=str(d.get('reason','')).strip();target=str(d.get('id',''))
  if not 3<=len(reason)<=500:raise ValueError('Enter an audit reason (3–500 characters).')
  if path=='players/update':
   if not db.execute('SELECT 1 FROM users WHERE id=?',(target,)).fetchone():raise ValueError('Player not found.')
   if self.staff_account(target):raise ValueError('Staff accounts are protected.')
   action=d.get('action');self.ensure(target)
   if action in ('ban','ranked'):
    minutes=int(d.get('value',0));
    if not -1<=minutes<=5256000:raise ValueError('Invalid duration.')
    field='ban_until' if action=='ban' else 'ranked_until';db.execute('UPDATE rr_staff_players SET '+field+'=?,reason=? WHERE uid=?',(253402300799 if minutes==-1 else now+minutes*60 if minutes else 0,reason,target))
    if minutes:g['QUEUE'].pop(target,None)
    if action=='ban' and minutes:
     for key,v in list(g['SESS'].items()):
      if v==target:g['SESS'].pop(key,None);g['ADMIN_SESS'].discard(key);self.sessions.pop(key,None)
   elif action=='revoke':
    for key,v in list(g['SESS'].items()):
     if v==target:g['SESS'].pop(key,None);g['ADMIN_SESS'].discard(key);self.sessions.pop(key,None)
   elif action=='title':db.execute('UPDATE rr_staff_players SET title=? WHERE uid=?',(str(d.get('value',''))[:40],target))
   elif action in ('elo','reset'):
    if role not in ('Owner','Administrator'):raise ValueError('Administrator permission required.')
    g['idle'](target)
    if action=='elo':
     v=int(d['value']);
     if not 0<=v<=10000:raise ValueError('Invalid Elo.')
     db.execute('UPDATE users SET elo=? WHERE id=?',(v,target))
    else:db.execute('UPDATE users SET elo=1000,wins=0,games=0 WHERE id=?',(target,));db.execute('DELETE FROM rr_player_stats WHERE uid=?',(target,))
   else:raise ValueError('Unknown player action.')
  elif path=='matches/cancel':
   r=g['ROOMS'].get(target)
   if not r or r['status']=='finished':raise ValueError('Only active matches can be cancelled.')
   r['test']=True;r['status']='finished';r['touched']=time.time() # no Elo has been awarded yet
  elif path=='matches/create':
   mode=d.get('mode','party');lang=d.get('locale','en');rounds=int(d.get('rounds',3));secs=int(d.get('seconds',30));ids=d.get('themes',[])
   if mode not in g['MODES'] or lang not in ('en','sr') or not 1<=rounds<=5 or not 10<=secs<=120 or not isinstance(ids,list) or (ids and (len(ids)!=rounds or len(set(ids))!=len(ids) or any(i not in g['pool'](lang) for i in ids))):raise ValueError('Invalid custom game.')
   # Hosted staff rooms are isolated tests; official tournaments use public cup mode.
   g['detach'](uid);r=g['newroom'](uid,mode,rounds,lang);r['custom_seconds']=secs;r['staff_test']=True
   if ids:r['themes']=ids
   self.audit(uid,path,r['code'],reason);return {'code':r['code']}
  elif path=='matches/tournament':
   host=str(d.get('host',''));lang=d.get('locale','en');capacity=int(d.get('capacity',32))
   if capacity not in (4,8,16,32,64,128) or lang not in ('en','sr'):raise ValueError('Invalid tournament capacity or language.')
   if not db.execute('SELECT 1 FROM users WHERE id=? AND test_account=0',(host,)).fetchone() or self.staff_account(host) or self.blocked(host,'ban_until'):raise ValueError('Choose a regular, active host account.')
   g['idle'](host);g['detach'](host);r=g['newroom'](host,'cup',3,lang);r['capacity']=capacity;r['official_tournament']=True
   self.audit(uid,path,r['code'],reason);return {'code':r['code']}
  elif path=='questions/save':target=self.theme_save(d)
  elif path=='questions/import':
   items=d.get('items');
   if not isinstance(items,list) or not 1<=len(items)<=25:raise ValueError('Import 1–25 category objects at a time.')
   # Validate each through normal editor; import commits only on success (reload memory on error).
   arr=g['THEMES'];backup=list(arr);disabled=set(self.disabled)
   try:
    for t in items:self.theme_save({'id':-1,'theme':t})
   except Exception:arr[:]=backup;self.disabled=disabled;raise
   target=len(items)
  elif path=='reports/resolve':
   status=d.get('status');
   if status not in ('resolved','dismissed','open'):raise ValueError('Invalid status.')
   if d.get('kind')=='flag':db.execute('UPDATE rr_staff_flags SET status=? WHERE id=?',(status,target))
   else:
    r=db.execute('SELECT theme,answer FROM rr_staff_reports WHERE id=?',(target,)).fetchone()
    if not r:raise ValueError('Report not found.')
    db.execute('UPDATE rr_staff_reports SET status=? WHERE theme=? AND answer=?',(status,r['theme'],r['answer']))
  elif path=='seasons/end':
   if any(r['mode']=='ranked' and r['status'] in ('playing','break') for r in g['ROOMS'].values()):raise ValueError('Wait for ranked matches to finish.')
   g['COMP'].rollover(g['ROOMS'].values(),force=True)
  elif path in ('site/save','seasons/save'):
   changes=d.get('settings',{});allowed={'season_days','k_factor','reset_percent','top250_games','rank_thresholds','season_reward'} if section=='seasons' else set(DEFAULT)-{'season_days','k_factor','reset_percent','top250_games','rank_thresholds','season_reward'}
   if not isinstance(changes,dict) or not set(changes)<=allowed:raise ValueError('Invalid setting.')
   for k,v in changes.items():
    if k in ('season_days','k_factor','reset_percent','top250_games','round_seconds','journey_seconds','event_multiplier'):
     lo,hi={'season_days':(15,120),'k_factor':(16,64),'reset_percent':(0,100),'top250_games':(1,100),'round_seconds':(10,120),'journey_seconds':(10,120),'event_multiplier':(1,3)}[k]
     if type(v)!=int or not lo<=v<=hi:raise ValueError('Invalid numeric setting: '+k)
    elif k in ('maintenance','registration') and type(v)!=bool:raise ValueError('Expected boolean.')
    elif k=='rank_thresholds' and (not isinstance(v,list) or len(v)!=7 or v[0]!=0 or any(type(x)!=int or not 0<=x<=10000 for x in v) or any(a>=b for a,b in zip(v,v[1:]))):raise ValueError('Seven strictly increasing rank thresholds starting at 0 required.')
    elif k in ('announcement_en','announcement_sr','event_name','season_reward') and (not isinstance(v,str) or len(v)>500):raise ValueError('Text too long.')
    elif k=='disabled_modes' and (not isinstance(v,list) or any(x not in list(g['MODES'])+['ranked','journey','daily','solo'] for x in v)):raise ValueError('Invalid disabled modes.')
    elif k=='background' and v not in ('ocean','night','winter','countryside'):raise ValueError('Invalid background.')
    elif k=='distance' and (not isinstance(v,list) or len(v)!=6 or v[0]!=0 or any(type(x)!=int or not 0<=x<=1000 for x in v)):raise ValueError('Distance needs six integers.')
    elif k in ('daily_en','daily_sr') and (not isinstance(v,list) or (v and (len(v)!=8 or len(set(v))!=8 or any(i not in g['pool'](k[-2:]) for i in v)))):raise ValueError('Choose eight unique enabled category IDs.')
    elif k=='route' and (not isinstance(v,list) or len(v)>30 or (v and not any(isinstance(x,dict) and x.get('km')==0 for x in v)) or any(not isinstance(x,dict) or type(x.get('km'))!=int or not 0<=x['km']<=8000 or not isinstance(x.get('name'),str) or len(x['name'])>80 or x.get('country','RS') not in ('RS','MK','AL') or x.get('biome','plains') not in ('plains','river','city','hills','mountains','lake','coast') for x in v)):raise ValueError('Route: [{km, name}]')
    elif k=='translations' and (not isinstance(v,dict) or len(v)>250 or any(not isinstance(x,str) or not isinstance(y,str) or len(x)>200 or len(y)>300 for x,y in v.items())):raise ValueError('Invalid translations.')
    elif k=='rank_icons' and (not isinstance(v,dict) or any(x not in ['bronze','silver','gold','platinum','diamond','master','grandmaster','top250'] or not isinstance(y,str) or len(y)>180000 or not re.fullmatch(r'data:image/png;base64,[A-Za-z0-9+/=]+',y) for x,y in v.items())):raise ValueError('Upload small PNG rank icons only.')
   for k,v in changes.items():self.put(k,v)
  elif path=='clans/update':
   r=db.execute('SELECT * FROM rr_clans WHERE id=?',(target,)).fetchone()
   if not r:raise ValueError('Clan not found.')
   action=d.get('action');v=str(d.get('value',''))
   if action in ('name','tag'):
    if not re.fullmatch(r'[A-Za-z0-9 ČĆŽŠĐčćžšđ_-]{3,24}' if action=='name' else r'[A-Z0-9]{2,5}',v):raise ValueError('Invalid name or tag.')
    db.execute('UPDATE rr_clans SET '+action+'=? WHERE id=?',(v,target))
   elif action=='points':
    pts=int(v);
    if not 0<=pts<=1000000:raise ValueError('Invalid points.')
    db.execute('INSERT INTO rr_clan_points VALUES(?,?,?) ON CONFLICT(season,clan) DO UPDATE SET points=excluded.points',(g['COMP'].season()['id'],target,pts))
   elif action=='kick':
    if v==r['owner']:raise ValueError('Transfer ownership first.')
    db.execute('DELETE FROM rr_clan_members WHERE uid=? AND clan=?',(v,target))
   elif action=='owner':
    if not db.execute('SELECT 1 FROM rr_clan_members WHERE uid=? AND clan=?',(v,target)).fetchone():raise ValueError('Select a clan member.')
    db.execute('UPDATE rr_clans SET owner=? WHERE id=?',(v,target))
   elif action in ('verified','reward'):
    db.execute('INSERT INTO rr_staff_clans(id) VALUES(?) ON CONFLICT(id) DO NOTHING',(target,));db.execute('UPDATE rr_staff_clans SET '+action+'=? WHERE id=?',(int(v=='true') if action=='verified' else v[:100],target))
   else:raise ValueError('Invalid clan action.')
  elif path=='roles/update':
   v=d.get('role');r=db.execute('SELECT test_account FROM users WHERE id=?',(target,)).fetchone()
   if not r or r['test_account'] or self.owner_candidate(target):raise ValueError('Choose a non-test, non-owner account.')
   g['idle'](target)
   if v=='None':db.execute('DELETE FROM rr_staff_roles WHERE uid=?',(target,))
   elif v in ROLES and v!='Owner':db.execute('INSERT INTO rr_staff_roles VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET role=excluded.role',(target,v))
   else:raise ValueError('Invalid role.')
  else:raise ValueError('Unknown action.')
  self.audit(uid,path,target,reason);return {'ok':True}

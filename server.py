import datetime, json, time, random, secrets, re, hashlib, hmac, sqlite3, threading, unicodedata, os
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from database import Database
P=Path(__file__).parent; THEMES=json.loads((P/'themes.json').read_text(encoding='utf-8')); LOCK=threading.RLock(); SESS={}; ROOMS={}; ACTIVE={}; QUEUE={}; DB=Database(P)
DB.execute('CREATE TABLE IF NOT EXISTS daily_runs (uid TEXT NOT NULL, day TEXT NOT NULL, lang TEXT NOT NULL, score INTEGER NOT NULL DEFAULT 0, finished INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(uid,day,lang))');DB.commit()
AUTH_LIMIT={}
MODES={'party':8,'teams':8,'cup':32,'draft':8,'elimination':16}
DIST=[0,5,15,35,80,150]
LANGS={}
def pool(lang):return [i for i,t in enumerate(THEMES) if (t.get('locale')=='sr')==(lang=='sr')]
def lang_of(d):return 'sr' if d.get('lang')=='sr' else 'en'
def public_theme(i):
 t=THEMES[i];return {k:t[k] for k in ('id','name','name_sr','icon') if k in t}
def remaining_players(r):return [u for u,p in r['players'].items() if not p.get('out')]
def round_score(r,u):return sum(a['points'] for a in r['players'][u]['answers'] if a['round']==r['round']+1)
def winner_key(r,u):return (round_score(r,u),-r['players'][u].get('last_answer',float('inf')) if round_score(r,u) else -float('inf'), -r['order'].index(u))
def team_scores(r):return {k:sum(p['score'] for p in r['players'].values() if p.get('team')==k) for k in ('A','B')}
def datekey():return datetime.datetime.now(datetime.timezone.utc).date().isoformat()
def advance_draft(r):
 if r['draft_choices']:
  r['themes'].append(r['draft_choices'].pop(0))
 if len(r['themes'])>=r['rounds'] or not r['draft_choices']:
  r['status']='playing';r['round']=0;r['until']=time.time()+30
 else:r['draft_turn']+=1;r['until']=time.time()+15

ADMIN_SESS=set()
# Public sandbox password, never a credential for privileged administration.
TEST_ACCOUNT_PASSWORD='admin123'
ADMIN_PASSWORD=os.environ.get('RR_ADMIN_PASSWORD','')
ADMIN_EMAIL=os.environ.get('RR_ADMIN_EMAIL','').strip().lower()
ADMIN_ENABLED=bool(ADMIN_EMAIL and len(ADMIN_PASSWORD)>=20 and ADMIN_PASSWORD!='admin123')
def is_test(uid):
 r=DB.execute('SELECT test_account FROM users WHERE id=?',(uid,)).fetchone()
 return bool(r and r['test_account'])
def designated_admin(uid):
 if not ADMIN_ENABLED or not uid:return False
 r=DB.execute('SELECT email FROM users WHERE id=?',(uid,)).fetchone()
 return bool(r and (r['email'] or '').lower()==ADMIN_EMAIL)
def eligible_admin(uid):
 return bool(uid and (is_test(uid) or designated_admin(uid)))
def is_admin(uid):
 return eligible_admin(uid) and any(SESS.get(t)==uid for t in ADMIN_SESS)
def account_state(uid,token):
 return {'token':token,'user':dict(private_player(uid),admin=token in ADMIN_SESS and eligible_admin(uid),admin_available=eligible_admin(uid),test_account=is_test(uid))}
def idle(uid):
 r=ROOMS.get(ACTIVE.get(uid))
 if r and r['status'] in ('playing','break','lobby','draft'):raise ValueError('Leave or finish your match first.')
 QUEUE.pop(uid,None)

def valid_name(n): return bool(re.fullmatch(r'[A-Za-z0-9_]{3,20}',n))
def valid_email(e): return len(e)<=254 and bool(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',e))
def private_player(uid):
 p=player(uid); r=DB.execute('SELECT email FROM users WHERE id=?',(uid,)).fetchone()
 if r:p['email']=r['email']
 return p
CYR=dict(zip('абвгдђежзијклљмнњопрстћуфхцчџш', ['a','b','v','g','d','đ','e','ž','z','i','j','k','l','lj','m','n','nj','o','p','r','s','t','ć','u','f','h','c','č','dž','š']))
def norm(s):
 s=''.join(CYR.get(c,c) for c in s.lower());return re.sub(r'[^a-z0-9 +#]', '', unicodedata.normalize('NFKD',s.lower().replace('-',' ').replace('đ','dj')).encode('ascii','ignore').decode()).strip()
def lookup(t,raw):
 a=norm(raw); d={norm(k):k for k in t['answers']}; [d.setdefault(norm(v),k) for k,v in t.get('answers_sr',{}).items()]; a=t['aliases'].get(a,a); k=d.get(norm(a));
 if not k:
  for v in ([a[:-1]] if a.endswith('s') else [])+([a[:-2]] if a.endswith('es') else [])+([a[:-3]+'y'] if a.endswith('ies') else []):
   if v in d:k=d[v];break
 return (k,t['answers'][k]) if k else (None,0)
def digest(p,s):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),180000).hex()
def player(uid):
 r=DB.execute('SELECT id,name,elo,wins,games FROM users WHERE id=?',(uid,)).fetchone()
 if r:return dict(r)
 return {'id':uid,'name':'Guest '+uid[-4:].upper(),'elo':None,'wins':0,'games':0}
def newroom(uid,mode,rounds=3,lang="en"):
 code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
 while code in ROOMS:code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
 r={'code':code,'host':uid,'mode':mode,'rounds':rounds,'players':{},'status':'lobby','round':0,'lang':lang,'themes':random.sample(pool(lang),rounds),'until':0,'touched':time.time()};ROOMS[code]=r;join(r,uid);return r
def join(r,u):
 r['players'][u]={'score':0,'distance':0,'answers':[],'delta':0}; ACTIVE[u]=r['code'];r['touched']=time.time()
def start(r):
 r['test']=any(is_test(u) or is_admin(u) for u in r['players']);r['status']='playing';r['round']=0;r['until']=time.time()+(25 if r['mode'] in ('daily','journey') else 30);r['order']=list(r['players']);random.shuffle(r['order'])
 if r['mode']=='teams':
  for i,u in enumerate(r['order']):r['players'][u]['team']='A' if i%2==0 else 'B'
 if r['mode']=='elimination':
  r['rounds']=len(r['players'])-1;r['themes']=random.sample(pool(r['lang']),r['rounds'])
 if r['mode']=='cup':
  r['rounds']=(len(r['players'])).bit_length()-1;r['themes']=random.sample(pool(r['lang']),r['rounds']);r['pairs']=[r['order'][i:i+2] for i in range(0,len(r['order']),2)]
 if r['mode']=='draft':
  r['draft_choices']=random.sample(pool(r['lang']),r['rounds']+3);r['themes']=[];r['draft_turn']=0;r['status']='draft';r['until']=time.time()+15

def finish(r):
 if r['mode']=='ranked' and len(r['players'])==2 and not r.get('test'):
  a,b=list(r['players']);pa,pb=player(a),player(b);sa,sb=r['players'][a]['score'],r['players'][b]['score'];out=1 if sa>sb else 0 if sa<sb else .5;expected=1/(1+10**((pb['elo']-pa['elo'])/400));delta=round(32*(out-expected));
  for uid,p,d,w in [(a,pa,delta,int(out==1)),(b,pb,-delta,int(out==0))]:
   actual=max(0,p['elo']+d)-p['elo'];r['players'][uid]['delta']=actual;DB.execute('UPDATE users SET elo=elo+?,wins=wins+?,games=games+1 WHERE id=?',(actual,w,uid))
  DB.commit()
 if r['mode']=='daily' and not r.get('test') and r['host'].startswith('u'):
  DB.execute('UPDATE daily_runs SET score=?,finished=1 WHERE uid=? AND day=? AND lang=?',(r['players'][r['host']]['distance'],r['host'],r['day'],r['lang']));DB.commit()
 r['status']='finished';r['touched']=time.time()
def tick(r):
 now=time.time()
 if r['status']=='draft' and now>=r['until']:advance_draft(r)
 while r['status'] in ('playing','break') and now>=r['until']:
  if r['status']=='playing':
   if r['mode']=='elimination':
    active=remaining_players(r)
    if len(active)>1:r['players'][min(active,key=lambda u:winner_key(r,u))]['out']=True
   if r['mode']=='cup':
    winners=[]
    for pair in r['pairs']:
     win=max(pair,key=lambda u:winner_key(r,u));winners.append(win)
     for u in pair:
      if u!=win:r['players'][u]['out']=True
    r['last_pairs']=[{'players':pair,'winner':win} for pair,win in zip(r['pairs'],winners)]
    r['pairs']=[winners[i:i+2] for i in range(0,len(winners),2)] if len(winners)>1 else []
   r['status']='break';r['until']+=5
  elif r['round']+1>=r['rounds']:finish(r)
  else:r['round']+=1;r['status']='playing';r['until']+=25 if r['mode'] in ('daily','journey') else 30

def state(r,u,token=None):
 tick(r); t=THEMES[r['themes'][r['round']]] if r['themes'] else THEMES[r['draft_choices'][0]]; own=r['players'][u]; reveal=r['status'] in ('break','finished')
 def translated(v):
  return [dict(a,word_sr=THEMES[a['themeId']].get('answers_sr',{}).get(a['word'],a['word'])) for a in v]
 def entries():
  return [[w,p,t.get('answers_sr',{}).get(w,w)] for w,p in sorted(t['answers'].items(),key=lambda x:(-x[1],x[0]))]
 result={'code':r['code'],'host':r['host']==u,'mode':r['mode'],'lang':r['lang'],'capacity':MODES.get(r['mode'],2),'duration':25 if r['mode'] in ('daily','journey') else 30,'test':bool(r.get('test')),'status':r['status'],'round':r['round']+1,'rounds':r['rounds'],'remaining':max(0,r['until']-time.time()),'theme':{'id':t['id'],'name':t['name'],'name_sr':t.get('name_sr',t['name']),'icon':t['icon']},'players':[dict(id=k,name=player(k)['name'],score=v['score'],distance=v.get('distance',0),out=v.get('out',False),team=v.get('team'),round_score=round_score(r,k),delta=v['delta'],me=k==u,answers=translated(v['answers']) if k==u or reveal else []) for k,v in r['players'].items()], 'answers':translated([a for a in own['answers'] if a['round']==r['round']+1]), 'examples':entries()[:5] if reveal else []}
 if r['mode']=='teams':result['teams']=team_scores(r)
 if r['mode']=='cup':result['pairs']=[[{'id':k,'name':player(k)['name']} for k in pair] for pair in r.get('pairs',[])];result['last_pairs']=[{'players':[player(k)['name'] for k in x['players']],'winner':player(x['winner'])['name']} for x in r.get('last_pairs',[])]
 if r['status']=='draft':
  result['theme']=None;result['draft']={'choices':[public_theme(i) for i in r['draft_choices']],'chosen':[public_theme(i) for i in r['themes']],'turn':r['order'][r['draft_turn']%len(r['order'])],'name':player(r['order'][r['draft_turn']%len(r['order'])])['name']}
 if r['mode']=='daily':result['day']=r['day']
 if r['status']!='draft' and r.get('test') and token in ADMIN_SESS and eligible_admin(u):result['theme']['admin_answers']=entries()
 return result

def detach(uid):
 code=ACTIVE.get(uid);r=ROOMS.get(code)
 if r:
  tick(r)
  if r['status'] in ('playing','break','draft') and r['mode'] not in ('solo','journey'):raise ValueError('Finish your current match first.')
  if r['mode'] in ('solo','journey'):ROOMS.pop(code,None)
  if r['status']=='lobby':
   r['players'].pop(uid,None)
   if not r['players']:ROOMS.pop(code,None)
   elif r['host']==uid:r['host']=next(iter(r['players']))
 ACTIVE.pop(uid,None);QUEUE.pop(uid,None)
def api(path,d,token,local=False):
 now=time.time()
 for r in list(ROOMS.values()):
  tick(r)
  if r['status'] in ('lobby','finished') and now-r['touched']>7200:
   ROOMS.pop(r['code'],None)
   for k in r['players']:
    if ACTIVE.get(k)==r['code']:ACTIVE.pop(k,None)
 for k,v in list(QUEUE.items()):
  if now-v[0]>20:QUEUE.pop(k,None)
 uid=SESS.get(token)
 if path=='/session':
  if not uid:uid='g'+secrets.token_hex(8);token=secrets.token_urlsafe(32);SESS[token]=uid
  return account_state(uid,token)
 if path=='/auth':
  name=str(d.get('name','')).strip(); email=str(d.get('email','')).strip().lower(); pw=str(d.get('password',''));action=d.get('action')
  if not 8<=len(pw)<=128:raise ValueError('Password must contain 8–128 characters.')
  if action=='register':
   if not valid_name(name):raise ValueError('Use a 3–20 character username (letters, numbers, underscore).')
   if not valid_email(email):raise ValueError('Enter a valid email address.')
   if DB.execute('SELECT 1 FROM users WHERE lower(name)=lower(?)',(name,)).fetchone():raise ValueError('Username taken.')
   if DB.execute('SELECT 1 FROM users WHERE lower(email)=lower(?)',(email,)).fetchone():raise ValueError('Email already registered.')
   if uid:detach(uid)
   new='u'+secrets.token_hex(12);salt=secrets.token_hex(16);DB.execute('INSERT INTO users(id,name,email,salt,hash) VALUES(?,?,?,?,?)',(new,name,email,salt,digest(pw,salt)));DB.commit()
  elif action=='login':
   identifier=email or name
   r=DB.execute('SELECT * FROM users WHERE lower(email)=lower(?) OR lower(name)=lower(?)',(identifier,identifier)).fetchone()
   if not r or not hmac.compare_digest(r['hash'],digest(pw,r['salt'])):raise ValueError('Incorrect email, username or password.')
   new=r['id']
   if uid:detach(uid)
  else:raise ValueError('Invalid action.')
  if hmac.compare_digest(pw.encode(),TEST_ACCOUNT_PASSWORD.encode()) and not is_test(new):idle(new)
  if uid:SESS.pop(token,None);ADMIN_SESS.discard(token)
  # The fixed password opts into a permanently isolated sandbox account.
  # It grants no access to other accounts or the official ranked ladder.
  token=secrets.token_urlsafe(32);SESS[token]=new
  if hmac.compare_digest(pw.encode(),TEST_ACCOUNT_PASSWORD.encode()) or (designated_admin(new) and hmac.compare_digest(pw.encode(),ADMIN_PASSWORD.encode())):
   DB.execute('UPDATE users SET test_account=1 WHERE id=?',(new,));DB.commit();ADMIN_SESS.add(token)
  return account_state(new,token)
 if path=='/settings':
  r=DB.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
  if not r:raise ValueError('Sign in first.')
  action=d.get('action')
  if action=='name':
   name=str(d.get('name','')).strip()
   if not valid_name(name):raise ValueError('Use a 3–20 character username (letters, numbers, underscore).')
   if DB.execute('SELECT 1 FROM users WHERE lower(name)=lower(?) AND id<>?',(name,uid)).fetchone():raise ValueError('Username taken.')
   DB.execute('UPDATE users SET name=? WHERE id=?',(name,uid))
  elif action in ('password','email'):
   old=str(d.get('current',''))
   if not 8<=len(old)<=128 or not hmac.compare_digest(r['hash'],digest(old,r['salt'])):raise ValueError('Incorrect current password.')
   if action=='email':
    email=str(d.get('email','')).strip().lower()
    if not valid_email(email):raise ValueError('Enter a valid email address.')
    if DB.execute('SELECT 1 FROM users WHERE lower(email)=lower(?) AND id<>?',(email,uid)).fetchone():raise ValueError('Email already registered.')
    DB.execute('UPDATE users SET email=? WHERE id=?',(email,uid))
    for key,value in list(SESS.items()):
     if value==uid:ADMIN_SESS.discard(key)
   else:
    pw=str(d.get('password',''))
    if not 8<=len(pw)<=128:raise ValueError('Password must contain 8–128 characters.')
    salt=secrets.token_hex(16);DB.execute('UPDATE users SET salt=?,hash=? WHERE id=?',(salt,digest(pw,salt),uid))
    for key,value in list(SESS.items()):
     if value==uid and key!=token:SESS.pop(key,None);ADMIN_SESS.discard(key)
  else:raise ValueError('Invalid action.')
  DB.commit();return account_state(uid,token)
 if path=='/leaderboard':return {'players':[dict(r) for r in DB.execute('SELECT name,elo,wins,games FROM users WHERE test_account=0 ORDER BY elo DESC,wins DESC,name LIMIT 100')]}
 if not uid:raise ValueError('Reconnect to the server.')
 if path=='/logout':detach(uid);SESS.pop(token,None);ADMIN_SESS.discard(token);return {}
 if path.startswith('/admin/'):
  if not eligible_admin(uid):raise ValueError('Admin access is not enabled for this account.')
  if player(uid)['elo'] is None:raise ValueError('Sign in first.')
  if path=='/admin/unlock':
   idle(uid)
   pw=str(d.get('password',''))
   configured=designated_admin(uid) and hmac.compare_digest(pw.encode(),ADMIN_PASSWORD.encode())
   sandbox=is_test(uid) and hmac.compare_digest(pw.encode(),TEST_ACCOUNT_PASSWORD.encode())
   if not (configured or sandbox):raise ValueError('Incorrect admin password.')
   DB.execute('UPDATE users SET test_account=1 WHERE id=?',(uid,));DB.commit();ADMIN_SESS.add(token);return account_state(uid,token)
  if token not in ADMIN_SESS:raise ValueError('Unlock the admin panel first.')
  if path=='/admin/lock':
   idle(uid);ADMIN_SESS.discard(token);return account_state(uid,token)
  if path=='/admin/elo':
   idle(uid); elo=d.get('elo')
   if type(elo) is not int or not 0<=elo<=10000:raise ValueError('Enter an integer Elo from 0 to 10000.')
   DB.execute('UPDATE users SET elo=? WHERE id=?',(elo,uid));DB.commit()
   print(f'ADMIN: {uid} set own Elo to {elo}',flush=True)
   return account_state(uid,token)
  raise ValueError('Invalid action.')
 if path=='/dailyboard':
  return {'day':datekey(),'players':[dict(x) for x in DB.execute('SELECT users.name,daily_runs.score FROM daily_runs JOIN users ON users.id=daily_runs.uid WHERE day=? AND lang=? AND finished=1 AND test_account=0 ORDER BY score DESC,name LIMIT 100',(datekey(),lang_of(d)))]}
 if path in ('/daily','/journey','/solo'):
  mode=path[1:];lang=lang_of(d)
  if mode=='daily':
   if not uid.startswith('u'):raise ValueError('Sign in to play the daily challenge.')
   current=ROOMS.get(ACTIVE.get(uid))
   if current and current['mode']=='daily' and current['day']==datekey() and current['lang']==lang:return state(current,uid,token)
   if not is_test(uid) and DB.execute('SELECT 1 FROM daily_runs WHERE uid=? AND day=? AND lang=?',(uid,datekey(),lang)).fetchone():raise ValueError('Daily challenge already attempted. Come back tomorrow.')
  detach(uid);r=newroom(uid,mode,8 if mode in ('daily','journey') else max(1,min(5,int(d.get('rounds',3)))),lang)
  if mode=='daily':
   r['day']=datekey();r['themes']=random.Random('rr-daily-v1:'+r['day']+lang).sample(pool(lang),8)
   if not is_test(uid):DB.execute('INSERT INTO daily_runs(uid,day,lang) VALUES(?,?,?)',(uid,r['day'],lang));DB.commit()
  start(r);return state(r,uid,token)
 if path=='/create':
  mode=d.get('mode','party');lang=lang_of(d)
  if mode not in MODES:raise ValueError('Invalid mode.')
  detach(uid);return state(newroom(uid,mode,max(1,min(5,int(d.get('rounds',3)))),lang),uid,token)
 if path=='/join':
  code=str(d.get('code','')).upper().strip();r=ROOMS.get(code)
  if not r or r['mode'] not in MODES or r['status']!='lobby':raise ValueError('Room not found or already started.')
  if uid in r['players']:return state(r,uid,token)
  if is_test(uid)!=is_test(r['host']):raise ValueError('Test accounts can only join rooms hosted by test accounts.')
  if len(r['players'])>=MODES[r['mode']]:raise ValueError('Room is full.')
  detach(uid);join(r,uid);return state(r,uid,token)
 if path=='/queue':
  if not uid.startswith('u'):raise ValueError('Create an account to play ranked.')
  r=ROOMS.get(ACTIVE.get(uid))
  if r and r['mode']=='ranked' and r['status']!='finished':return state(r,uid,token)
  detach(uid);QUEUE[uid]=(now,lang_of(d))
  candidates=[k for k in QUEUE if k!=uid and is_test(k)==is_test(uid) and QUEUE[k][1]==lang_of(d)]
  if candidates:
   other=min(candidates,key=lambda k:abs(player(k)['elo']-player(uid)['elo']));r=newroom(other,'ranked',3,lang_of(d));join(r,uid);QUEUE.pop(other,None);QUEUE.pop(uid,None);start(r);return state(r,uid,token)
  return {'status':'queue'}
 if path=='/leave':detach(uid);return {}
 r=ROOMS.get(ACTIVE.get(uid))
 if not r or uid not in r['players']:return {'status':'none'}
 r['touched']=now;tick(r)
 if path=='/start':
  if r['host']!=uid or r['status']!='lobby' or len(r['players'])<2:raise ValueError('At least two players are needed; the host starts the match.')
  n=len(r['players'])
  if r['mode']=='teams' and (n<4 or n%2):raise ValueError('Teams requires 4, 6 or 8 players.')
  if r['mode']=='cup' and n not in (4,8,16,32):raise ValueError('World Cup requires 4, 8, 16 or 32 players.')
  start(r)
 if path=='/draft':
  if r['status']!='draft' or r['order'][r['draft_turn']%len(r['order'])]!=uid:raise ValueError('Not your draft turn.')
  choice=d.get('theme')
  if choice not in r['draft_choices']:raise ValueError('Choose an available category.')
  r['draft_choices'].remove(choice);r['draft_choices'].insert(0,choice);advance_draft(r)
 if path=='/answer':
  if r['status']!='playing':raise ValueError('Round is over.')
  raw=str(d.get('answer',''))[:100];k,pts=lookup(THEMES[r['themes'][r['round']]],raw);p=r['players'][uid];
  if p.get('out'):raise ValueError('You have been eliminated.')
  if r['mode'] in ('journey','daily') and any(a['round']==r['round']+1 for a in p['answers']):raise ValueError('You already submitted an answer.')
  if not k:return {'feedback':'Not in the answer bank. Try another!','points':0,'state':state(r,uid,token)}
  if any(a['word']==k and a['round']==r['round']+1 for a in p['answers']):return {'feedback':'Already counted this round.','points':0,'state':state(r,uid,token)}
  p['score']+=pts;p['last_answer']=time.time();p['distance']=p.get('distance',0)+DIST[pts];p['answers'].append({'word':k,'points':pts,'round':r['round']+1,'themeId':r['themes'][r['round']]});return {'feedback':k,'points':pts,'state':state(r,uid,token)}
 return state(r,uid,token)
class H(BaseHTTPRequestHandler):
 def send(self,data,status=200,typ='application/json'):
  b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path.split('?')[0] in ('/','/index.html'):self.send((P/'index.html').read_bytes(),typ='text/html; charset=utf-8')
  elif self.path.split('?')[0]=='/health':
   try:
    with LOCK:
     try:DB.execute('SELECT 1').fetchone();DB.commit()
     except Exception:DB.rollback();raise
    self.send({'status':'ok'})
   except Exception:
    self.send({'status':'unavailable'},503)
  else:self.send({'error':'Not found'},404)
 def do_POST(self):
  if not self.path.startswith('/api/'):return self.send({'error':'Not found'},404)
  try:
   n=int(self.headers.get('Content-Length',0));
   if n<0 or n>8192:raise ValueError('Request too large.')
   d=json.loads(self.rfile.read(n) or b'{}');
   if not isinstance(d,dict):raise ValueError('Invalid request.')
   token=self.headers.get('Authorization','').removeprefix('Bearer ')
   with LOCK:
    if self.path in ('/api/auth','/api/settings','/api/admin/unlock'):
     now=time.time(); ip=self.client_address[0]
     for k,v in list(AUTH_LIMIT.items()):
      if now-v[0]>60:AUTH_LIMIT.pop(k,None)
     first,count=AUTH_LIMIT.get(ip,(now,0))
     if count>=20:raise ValueError('Too many requests. Try again in a minute.')
     AUTH_LIMIT[ip]=(first,count+1)
    try:
     result=api(self.path[4:],d,token)
     DB.commit()
    except Exception:
     DB.rollback();raise
   self.send(result)
  except (ValueError,TypeError,KeyError) as e:
   self.send({'error':str(e)},400)
  except Exception as e:
   print(type(e).__name__,flush=True);self.send({'error':'Server error'},500)
 def log_message(self,*args):pass
if __name__=='__main__':
 port=int(os.environ.get('PORT','8000')); print(f'Rarity Rush listening on http://localhost:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),H).serve_forever()

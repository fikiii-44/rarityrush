"""Persistent competitive features; called under server's global lock."""
import datetime as dt, json, secrets, re

class Competitive:
 def __init__(self,db):
  self.db=db;self.settings={}
  for sql in [
   'CREATE TABLE IF NOT EXISTS rr_season (id INTEGER PRIMARY KEY, start_day TEXT NOT NULL)',
   'CREATE TABLE IF NOT EXISTS rr_season_archive (season INTEGER NOT NULL, uid TEXT NOT NULL, name TEXT NOT NULL, elo INTEGER NOT NULL, wins INTEGER NOT NULL, games INTEGER NOT NULL, PRIMARY KEY(season,uid))',
   'CREATE TABLE IF NOT EXISTS rr_player_stats (uid TEXT PRIMARY KEY, streak INTEGER NOT NULL DEFAULT 0, best INTEGER NOT NULL DEFAULT 0, season_wins INTEGER NOT NULL DEFAULT 0, season_games INTEGER NOT NULL DEFAULT 0)',
   'CREATE TABLE IF NOT EXISTS rr_clans (id TEXT PRIMARY KEY, name TEXT NOT NULL, tag TEXT NOT NULL, invite TEXT NOT NULL UNIQUE, owner TEXT NOT NULL)',
   'CREATE UNIQUE INDEX IF NOT EXISTS rr_clan_name ON rr_clans(lower(name))',
   'CREATE UNIQUE INDEX IF NOT EXISTS rr_clan_tag ON rr_clans(lower(tag))',
   'CREATE TABLE IF NOT EXISTS rr_clan_members (uid TEXT PRIMARY KEY, clan TEXT NOT NULL)',
   'CREATE INDEX IF NOT EXISTS rr_clan_members_idx ON rr_clan_members(clan)',
   'CREATE TABLE IF NOT EXISTS rr_clan_points (season INTEGER NOT NULL, clan TEXT NOT NULL, points INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(season,clan))',
   'CREATE TABLE IF NOT EXISTS rr_observations (day TEXT NOT NULL, uid TEXT NOT NULL, theme INTEGER NOT NULL, word TEXT NOT NULL, PRIMARY KEY(day,uid,theme,word))',
   'CREATE INDEX IF NOT EXISTS rr_observation_theme ON rr_observations(theme,word)',
   'CREATE TABLE IF NOT EXISTS rr_daily_rarity (day TEXT NOT NULL, lang TEXT NOT NULL, snapshot TEXT NOT NULL, PRIMARY KEY(day,lang))',
  ]:db.execute(sql)
  db.execute('INSERT INTO rr_season(id,start_day) VALUES(1,?) ON CONFLICT(id) DO NOTHING',(self.today(),));db.commit()
 @staticmethod
 def today():return dt.datetime.now(dt.timezone.utc).date().isoformat()
 def season(self):
  r=self.db.execute('SELECT id,start_day FROM rr_season ORDER BY id DESC LIMIT 1').fetchone();end=dt.date.fromisoformat(r['start_day'])+dt.timedelta(days=self.settings.get('season_days',60))
  return {'id':r['id'],'start':r['start_day'],'end':end.isoformat()}
 def rollover(self,rooms,force=False):
  s=self.season()
  if (not force and self.today()<s['end']) or any(r['mode']=='ranked' and not r.get('test') and r['status'] in ('playing','break') for r in rooms):return
  self.db.execute('INSERT INTO rr_season_archive(season,uid,name,elo,wins,games) SELECT ?,u.id,u.name,u.elo,COALESCE(p.season_wins,0),COALESCE(p.season_games,0) FROM users u LEFT JOIN rr_player_stats p ON p.uid=u.id WHERE u.test_account=0',(s['id'],))
  self.db.execute('UPDATE users SET elo=CASE WHEN elo<1000 THEN 1000-CAST((1000-elo)*?/100 AS INTEGER) ELSE 1000+CAST((elo-1000)*?/100 AS INTEGER) END WHERE test_account=0',(100-self.settings.get('reset_percent',50),)*2)
  reward=self.settings.get('season_reward','').strip()
  if reward:
   winner=self.db.execute('SELECT uid FROM rr_season_archive WHERE season=? AND games>=? ORDER BY elo DESC,wins DESC,uid LIMIT 1',(s['id'],self.settings.get('top250_games',5))).fetchone()
   if winner:
    self.db.execute('INSERT INTO rr_staff_players(uid,title) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET title=excluded.title',(winner['uid'],reward[:40]))
  self.db.execute('UPDATE rr_player_stats SET streak=0,season_wins=0,season_games=0')
  self.db.execute('INSERT INTO rr_season(id,start_day) VALUES(?,?)',(s['id']+1,self.today()));self.db.commit()
 def ensure_stats(self,uid):self.db.execute('INSERT INTO rr_player_stats(uid) VALUES(?) ON CONFLICT(uid) DO NOTHING',(uid,))
 def record_ranked(self,uid,outcome):
  self.ensure_stats(uid);self.db.execute('UPDATE rr_player_stats SET streak=CASE WHEN ?=1 THEN streak+1 ELSE 0 END, season_wins=season_wins+?,season_games=season_games+1 WHERE uid=?',(int(outcome==1),int(outcome==1),uid));self.db.execute('UPDATE rr_player_stats SET best=CASE WHEN streak>best THEN streak ELSE best END WHERE uid=?',(uid,))
  clan=self.db.execute('SELECT clan FROM rr_clan_members WHERE uid=?',(uid,)).fetchone()
  if clan and outcome>0:
   self.db.execute('INSERT INTO rr_clan_points(season,clan,points) VALUES(?,?,?) ON CONFLICT(season,clan) DO UPDATE SET points=rr_clan_points.points+excluded.points',(self.season()['id'],clan['clan'],3 if outcome==1 else 1))
 def ladder(self):
  rows=[dict(r) for r in self.db.execute('SELECT u.id,u.name,u.elo,u.wins,u.games,COALESCE(p.streak,0) AS streak,COALESCE(p.season_games,0) AS season_games,COALESCE(p.season_wins,0) AS season_wins,c.tag AS clan_tag FROM users u LEFT JOIN rr_player_stats p ON p.uid=u.id LEFT JOIN rr_clan_members m ON m.uid=u.id LEFT JOIN rr_clans c ON c.id=m.clan WHERE u.test_account=0 ORDER BY CASE WHEN COALESCE(p.season_games,0)>=? THEN 0 ELSE 1 END,u.elo DESC,COALESCE(p.season_wins,0) DESC,u.id LIMIT 250',(self.settings.get('top250_games',5),))];pos={}
  for i,r in enumerate(rows,1):
   r['position']=i;r['top250']=i if r['season_games']>=self.settings.get('top250_games',5) else None
   if r['top250']:pos[r['id']]=i
  return rows,pos
 def profile(self,uid):
  r=self.db.execute('SELECT * FROM rr_player_stats WHERE uid=?',(uid,)).fetchone();out={k:r[k] if r else 0 for k in ('streak','best','season_wins','season_games')};out['season']=self.season();out['top250']=self.ladder()[1].get(uid);return out
 def clan(self,uid):
  r=self.db.execute('SELECT c.* FROM rr_clans c JOIN rr_clan_members m ON m.clan=c.id WHERE m.uid=?',(uid,)).fetchone()
  if not r:return None
  c=dict(r);members=[dict(x) for x in self.db.execute('SELECT u.id,u.name,u.elo FROM users u JOIN rr_clan_members m ON m.uid=u.id WHERE m.clan=? AND u.test_account=0 ORDER BY u.elo DESC,u.id',(c['id'],))];return {'id':c['id'],'name':c['name'],'tag':c['tag'],'owner':c['owner']==uid,'invite':c['invite'] if c['owner']==uid else None,'members':[dict(name=m['name'],elo=m['elo'],owner=m['id']==c['owner']) for m in members]}
 def clan_action(self,uid,d):
  current=self.clan(uid);action=d.get('action')
  if action=='create':
   if current:raise ValueError('Leave your current clan first.')
   name=str(d.get('name','')).strip();tag=str(d.get('tag','')).upper().strip()
   if not re.fullmatch(r'[A-Za-z0-9 ČĆŽŠĐčćžšđ_-]{3,24}',name) or not re.fullmatch(r'[A-Z0-9]{2,5}',tag):raise ValueError('Clan name: 3–24 letters/numbers. Tag: 2–5 letters/numbers.')
   if self.db.execute('SELECT 1 FROM rr_clans WHERE lower(name)=lower(?) OR lower(tag)=lower(?)',(name,tag)).fetchone():raise ValueError('Clan name or tag already taken.')
   cid=secrets.token_hex(12);self.db.execute('INSERT INTO rr_clans(id,name,tag,invite,owner) VALUES(?,?,?,?,?)',(cid,name,tag,secrets.token_hex(5).upper(),uid));self.db.execute('INSERT INTO rr_clan_members(uid,clan) VALUES(?,?)',(uid,cid))
  elif action=='join':
   if current:raise ValueError('Leave your current clan first.')
   r=self.db.execute('SELECT id FROM rr_clans WHERE invite=?',(str(d.get('invite','')).strip().upper(),)).fetchone()
   if not r:raise ValueError('Invalid clan invitation.')
   if self.db.execute('SELECT COUNT(*) AS n FROM rr_clan_members WHERE clan=?',(r['id'],)).fetchone()['n']>=20:raise ValueError('Clan is full.')
   self.db.execute('INSERT INTO rr_clan_members(uid,clan) VALUES(?,?)',(uid,r['id']))
  elif action=='leave':
   if not current:raise ValueError('You are not in a clan.')
   self.db.execute('DELETE FROM rr_clan_members WHERE uid=?',(uid,));r=self.db.execute('SELECT uid FROM rr_clan_members WHERE clan=? ORDER BY uid LIMIT 1',(current['id'],)).fetchone()
   if current['owner']:
    if r:self.db.execute('UPDATE rr_clans SET owner=? WHERE id=?',(r['uid'],current['id']))
    else:self.db.execute('DELETE FROM rr_clans WHERE id=?',(current['id'],))
  elif action=='rotate':
   if not current or not current['owner']:raise ValueError('Only the clan leader can change the code.')
   self.db.execute('UPDATE rr_clans SET invite=? WHERE id=?',(secrets.token_hex(5).upper(),current['id']))
  else:raise ValueError('Invalid action.')
  return self.clan(uid)
 def clanboard(self):
  return [dict(r) for r in self.db.execute('SELECT c.name,c.tag,COALESCE(s.verified,0) AS verified,COALESCE(s.reward,\'\') AS reward,COALESCE(p.points,0) AS points,COUNT(m.uid) AS members FROM rr_clans c LEFT JOIN rr_clan_points p ON p.clan=c.id AND p.season=? LEFT JOIN rr_clan_members m ON m.clan=c.id LEFT JOIN users u ON u.id=m.uid LEFT JOIN rr_staff_clans s ON s.id=c.id WHERE u.test_account=0 GROUP BY c.id,c.name,c.tag,p.points,s.verified,s.reward ORDER BY points DESC,c.name LIMIT 100',(self.season()['id'],))]
 def snapshot(self,theme):
  rows=self.db.execute('SELECT word,COUNT(*) AS n FROM rr_observations o JOIN users u ON u.id=o.uid WHERE o.theme=? AND u.test_account=0 GROUP BY word',(theme,)).fetchall();total=sum(r['n'] for r in rows);users=self.db.execute('SELECT COUNT(DISTINCT uid) AS n FROM rr_observations o JOIN users u ON u.id=o.uid WHERE o.theme=? AND u.test_account=0',(theme,)).fetchone()['n'];return {'total':total,'users':users,'counts':{r['word']:r['n'] for r in rows}}
 def snapshots(self,ids,day=None,lang=None):
  if day:
   row=self.db.execute('SELECT snapshot FROM rr_daily_rarity WHERE day=? AND lang=?',(day,lang)).fetchone()
   if row:return json.loads(row['snapshot'])
  data={str(i):self.snapshot(i) for i in set(ids)}
  if day:self.db.execute('INSERT INTO rr_daily_rarity(day,lang,snapshot) VALUES(?,?,?)',(day,lang,json.dumps(data)))
  return data
 @staticmethod
 def rarity(snapshot,word,base):
  total=snapshot.get('total',0);n=snapshot.get('counts',{}).get(word,0);pct=100*n/total if total else None;ready=total>=100 and snapshot.get('users',0)>=10
  pts=(1 if pct>=20 else 2 if pct>=10 else 3 if pct>=5 else 4 if pct>=1 else 5) if ready else base
  return pts,{'percent':round(pct,2) if pct is not None else None,'sample':total,'players':snapshot.get('users',0),'live':ready}
 def observe(self,uid,theme,word):self.db.execute('INSERT INTO rr_observations(day,uid,theme,word) VALUES(?,?,?,?) ON CONFLICT(day,uid,theme,word) DO NOTHING',(self.today(),uid,theme,word))
 def summaries(self):
  return [dict(r) for r in self.db.execute('SELECT theme,COUNT(*) AS samples,COUNT(DISTINCT uid) AS players FROM rr_observations o JOIN users u ON u.id=o.uid WHERE u.test_account=0 GROUP BY theme')]

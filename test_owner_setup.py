import os,tempfile
os.environ['RR_SQLITE_PATH']=tempfile.mktemp(suffix='.sqlite3')
os.environ.pop('RR_OWNER_EMAIL',None);os.environ.pop('RR_OWNER_SECRET',None)
import server as s
from staff import Staff

def go(t,p,**d):
 try:
  r=s.api('/'+p,d,t);s.DB.commit();return r
 except Exception:
  s.DB.rollback();raise

def reg(name,pw):return go(None,'auth',action='register',name=name,email=name+'@example.test',password=pw)['token']
def denied(t,p,**d):
 try:go(t,p,**d)
 except ValueError:return
 raise AssertionError('Unauthorized: '+p)
owner=reg('owner','private-test-password');other=reg('other','private-test-password');demo=reg('demo','admin123');code=s.STAFF.setup_code
assert go(owner,'session')['user']['staff_setup'];assert not go(demo,'session')['user']['staff_setup']
denied(demo,'staff/unlock',secret=code);denied(other,'staff/unlock',secret='admin123');denied(owner,'staff/overview')
go(owner,'staff/unlock',secret=code);assert go(owner,'staff/overview')['role']=='Owner';assert not go(other,'session')['user']['staff_setup'];denied(other,'staff/unlock',secret=code)
go(owner,'staff/lock');denied(owner,'staff/overview');go(owner,'staff/unlock',secret='private-test-password');assert go(owner,'staff/overview')['role']=='Owner'
s.STAFF=Staff(s.DB,s.__dict__);assert s.STAFF.setup_code is None
new=go(None,'auth',action='login',email='owner@example.test',password='private-test-password')['token'];assert go(new,'staff/overview')['role']=='Owner';denied(other,'staff/overview');denied(demo,'staff/overview')
print('One-time setup, persistent ownership, automatic login, lock and test-account isolation passed.')

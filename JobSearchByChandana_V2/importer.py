import os, sqlite3, hashlib, requests
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse

def store(rows,path):
 if not isinstance(rows,list): raise ValueError('Expected list')
 now=datetime.now(timezone.utc); count=0
 with sqlite3.connect(path) as c:
  for j in rows:
   try:
    title,company,location,source,url=[str(j[k]).strip() for k in ('title','company','location','source','url')]
    posted=datetime.fromisoformat(j['posted'].replace('Z','+00:00')).astimezone(timezone.utc)
    if not now-timedelta(hours=24)<=posted<=now: continue
    if 'hyderabad' not in location.lower() or source not in ('LinkedIn','Naukri'): continue
    if j['category'].lower()!='it' or not 0<=float(j['min_experience'])<=float(j['max_experience'])<=60: continue
    host=urlparse(url).hostname or ''; domain={'LinkedIn':'linkedin.com','Naukri':'naukri.com'}[source]
    if urlparse(url).scheme!='https' or not (host==domain or host.endswith('.'+domain)): continue
    key=hashlib.sha256((title.lower()+'|'+company.lower()+'|'+location.lower()).encode()).hexdigest()
    c.execute('INSERT INTO jobs(id,title,company,location,source,url,posted) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,company=excluded.company,location=excluded.location,source=excluded.source,url=excluded.url,posted=excluded.posted WHERE excluded.posted>=jobs.posted',(key,title,company,location,source,url,posted.isoformat())); c.execute('UPDATE jobs SET min_experience=?,max_experience=?,description=?,work_mode=?,employment=?,salary=? WHERE id=?',(float(j['min_experience']),float(j['max_experience']),str(j.get('description','')),j.get('work_mode'),j.get('employment'),j.get('salary'),key)); count+=1
   except (KeyError,ValueError,TypeError,AttributeError): continue
 return count
if __name__=='__main__':
 r=requests.get(os.environ['JOB_FEED_URL'],headers={'Authorization':'Bearer '+os.environ['JOB_FEED_KEY']},timeout=60); r.raise_for_status()
 r=requests.post(os.environ['SITE_URL'].rstrip('/')+'/internal/import',json=r.json(),headers={'Authorization':'Bearer '+os.environ['IMPORT_TOKEN']},timeout=60); r.raise_for_status(); print(r.json())

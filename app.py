import os, sqlite3, secrets, hmac, re, io
from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request, redirect, session, abort, send_file
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS')=='1',MAX_CONTENT_LENGTH=6*1024*1024)
DB=os.path.abspath(os.getenv('DATABASE_PATH','jobs.db'))
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def init():
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,name TEXT,skills TEXT DEFAULT '',education TEXT DEFAULT ''); CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,title TEXT,company TEXT,location TEXT,source TEXT,url TEXT,posted TEXT); CREATE TABLE IF NOT EXISTS saved(user_id INTEGER REFERENCES users(id),job_id TEXT REFERENCES jobs(id),PRIMARY KEY(user_id,job_id));''')
  for table,cols in [('users',{'experience':'REAL DEFAULT 0','resume':'BLOB','resume_name':'TEXT','resume_text':'TEXT DEFAULT \'\''}),('jobs',{'min_experience':'REAL','max_experience':'REAL','description':'TEXT DEFAULT \'\'','work_mode':'TEXT','employment':'TEXT','salary':'REAL'})]:
   existing={r[1] for r in c.execute('PRAGMA table_info('+table+')')}
   for k,v in cols.items():
    if k not in existing: c.execute(f'ALTER TABLE {table} ADD COLUMN {k} {v}')
init()
@app.before_request
def csrf():
 if request.endpoint=='ingest': return
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and not hmac.compare_digest(session['csrf'],request.form.get('csrf','')): abort(400,'Session expired. Reload the page and retry.')
def user():
 with db() as c: return c.execute('SELECT * FROM users WHERE id=?',(session.get('uid'),)).fetchone()
@app.context_processor
def context(): return {'me':user()}
SKILLS=['python','java','javascript','typescript','sql','react','flask','django','spring boot','aws','azure','gcp','linux','docker','kubernetes','selenium','pytest','playwright','jenkins','git','rest api','html','css','c++','c#','node.js','devops','machine learning','excel','power bi','testing','automation','networking','.net','mysql','mongodb','hibernate','jira','ci/cd','api testing','microservices','data validation','rlhf','ai model evaluation']
def skills(text): return {s for s in SKILLS if re.search(r'(?<![\w])'+re.escape(s)+r'(?![\w])',text.lower())}
@app.get('/')
@app.get('/jobs/<tab>')
@app.get('/saved')
def home(tab='latest'):
 if request.path=='/saved': tab='saved'
 if tab not in ('latest','all','recommended','saved'): abort(404)
 if tab=='all': tab='recommended'
 days=1 if tab=='latest' else 15
 u=user()
 from urllib.parse import urlencode
 roles=['QA Automation Engineer','Software Test Engineer','API Testing','Cloud Support Engineer','Junior DevOps Engineer','Java Developer','Python Developer','Application Support Engineer','AI Operations Analyst','Data Quality Analyst','Full Stack Developer','Technical Support Engineer']
 links=[]
 for role in roles:
  for year in range(3):
   params={'experience':year}
   params['jobAge']=days
   links.append(dict(role=role,year=year,url='https://www.naukri.com/'+role.lower().replace(' ','-')+'-jobs-in-hyderabad?'+urlencode(params)))
 with db() as c:
  rows=[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY posted DESC')]; saved={r[0] for r in c.execute('SELECT job_id FROM saved WHERE user_id=?',(session.get('uid'),))}
 out=[]
 have=skills((u['skills'] or '')+' '+(u['resume_text'] or '')) if u else set()
 have=have or skills('python java javascript mysql mongodb react flask spring boot aws azure gcp linux kubernetes selenium pytest playwright jenkins git rest api testing automation html css hibernate jira ci/cd api testing microservices data validation rlhf ai model evaluation')
 for j in rows:
  if tab=='saved' and j['id'] not in saved: continue
  if tab!='saved':
   try:
    posted=datetime.fromisoformat(j['posted'].replace('Z','+00:00'))
    if posted.tzinfo is None: posted=posted.replace(tzinfo=timezone.utc)
    now=datetime.now(timezone.utc)
    if not now-timedelta(days=days)<=posted<=now: continue
   except (ValueError,TypeError,AttributeError): continue
  if j['min_experience'] is None or j['min_experience']>2: continue
  required=skills(j['title']+' '+(j['description'] or '')); match=required&have
  j['match']=round(100*len(match)/len(required)) if required else 0
  j['matched']=sorted(match)
  j['missing']=sorted(required-have)
  q=request.args.get('q','').strip().lower()
  if q and q not in (j['title']+' '+j['company']+' '+(j['description'] or '')).lower(): continue
  # Include all eligible jobs; rank by skill overlap.
  out.append(j)
 if tab=='recommended': out.sort(key=lambda j:j['match'],reverse=True)
 return render_template('index.html',jobs=out,saved=saved,tab=tab,days=days,links=links,last_updated=max((j['posted'] for j in rows),default=None))

@app.route('/auth/<mode>',methods=['GET','POST'])
def auth(mode):
 if mode not in ('login','register'): abort(404)
 error=''
 if request.method=='POST':
  email=request.form.get('email','').strip().lower(); pw=request.form.get('password',''); name=request.form.get('name','').strip()
  with db() as c:
   if mode=='register':
    if not name or '@' not in email or len(pw)<8: error='Enter name, email and password of at least 8 characters.'
    else:
     try: c.execute('INSERT INTO users(email,password,name) VALUES(?,?,?)',(email,generate_password_hash(pw),name))
     except sqlite3.IntegrityError: error='Email already registered.'
   if not error:
    u=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if u and check_password_hash(u['password'],pw): session.clear(); session['uid']=u['id']; return redirect('/')
    error='Invalid email or password.'
 return render_template('auth.html',mode=mode,error=error)
@app.post('/logout')
def logout(): session.clear(); return redirect('/')
@app.route('/profile',methods=['GET','POST'])
def profile():
 u=user()
 if not u: return redirect('/auth/login')
 error=''
 if request.method=='POST':
  try:
   with db() as c:
    if request.form.get('action')=='delete': c.execute('UPDATE users SET resume=NULL,resume_name=NULL,resume_text=\'\' WHERE id=?',(u['id'],))
    else:
     exp=float(request.form.get('experience',0)); assert 0<=exp<=60
     upload=request.files.get('resume'); data=None
     if upload and upload.filename:
      data=upload.read(5*1024*1024+1); assert len(data)<=5*1024*1024
      name=os.path.basename(upload.filename); ext=name.lower().rsplit('.',1)[-1]
      if ext=='pdf':
       from pypdf import PdfReader
       text=' '.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(data)).pages[:50])
      elif ext=='docx':
       from docx import Document
       text=' '.join(p.text for p in Document(io.BytesIO(data)).paragraphs)
      else: raise ValueError()
      if not text.strip(): raise ValueError()
      c.execute('UPDATE users SET resume=?,resume_name=?,resume_text=? WHERE id=?',(data,name,text[:100000],u['id']))
     c.execute('UPDATE users SET name=?,skills=?,education=?,experience=? WHERE id=?',(request.form.get('name','').strip() or u['name'],request.form.get('skills',''),request.form.get('education',''),exp,u['id']))
   return redirect('/profile')
  except Exception: error='Could not save. Use a readable PDF or DOCX under 5 MB and valid experience.'
 return render_template('profile.html',u=user(),error=error,detected=sorted(skills(u['resume_text'] or '')))
@app.get('/resume')
def resume():
 u=user()
 if not u or not u['resume']: abort(404)
 return send_file(io.BytesIO(u['resume']),download_name=u['resume_name'],as_attachment=True,mimetype='application/octet-stream',max_age=0)
@app.post('/save/<job_id>')
def save(job_id):
 u=user()
 if not u: return redirect('/auth/login')
 with db() as c:
  if c.execute('SELECT 1 FROM saved WHERE user_id=? AND job_id=?',(u['id'],job_id)).fetchone(): c.execute('DELETE FROM saved WHERE user_id=? AND job_id=?',(u['id'],job_id))
  elif c.execute('SELECT 1 FROM jobs WHERE id=?',(job_id,)).fetchone(): c.execute('INSERT INTO saved VALUES(?,?)',(u['id'],job_id))
 return redirect('/jobs/all')
@app.post('/internal/import')
def ingest():
 token=os.getenv('IMPORT_TOKEN','')
 if not token or not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+token): abort(401)
 from importer import store
 return {'imported':store(request.get_json(),DB)}
if __name__=='__main__': app.run(port=8000)

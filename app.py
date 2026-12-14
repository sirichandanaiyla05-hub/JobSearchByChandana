import os, sqlite3, secrets, hmac
from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('HTTPS')=='1')
DB=os.environ.get('DATABASE_PATH','jobs.db')
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def init():
 with db() as c: c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,name TEXT,skills TEXT DEFAULT '',education TEXT DEFAULT ''); CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,title TEXT,company TEXT,location TEXT,source TEXT,url TEXT,posted TEXT); CREATE TABLE IF NOT EXISTS saved(user_id INTEGER REFERENCES users(id),job_id TEXT REFERENCES jobs(id),PRIMARY KEY(user_id,job_id));''')
init()

@app.before_request
def csrf():
    if request.endpoint == 'ingest':
        return

    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(24)

    if request.method == 'POST':
        submitted_token = request.form.get('csrf', '')
        session_token = session.get('csrf', '')

        if not submitted_token or not hmac.compare_digest(
            session_token, submitted_token
        ):
            if request.endpoint == 'auth':
                return render_template(
                    'auth.html',
                    mode=request.view_args.get('mode', 'login'),
                    error='Session expired. Please try again.'
                ), 400

            abort(400, description='Session expired. Refresh the page and try again.')
@app.route('/')
def home():
 q=request.args.get('q','').strip(); source=request.args.get('source',''); cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
 with db() as c:
  jobs=c.execute('SELECT * FROM jobs WHERE posted>=? AND (title LIKE ? OR company LIKE ?) AND (?="" OR source=?) ORDER BY posted DESC',(cutoff,'%'+q+'%','%'+q+'%',source,source)).fetchall()
  saved={r[0] for r in c.execute('SELECT job_id FROM saved WHERE user_id=?',(session.get('uid'),))}
 return render_template('index.html',jobs=jobs,saved=saved,q=q,source=source)
@app.route('/auth/<mode>',methods=['GET','POST'])
def auth(mode):
 if mode not in ('login','register'): abort(404)
 error=''
 if request.method=='POST':
  email=request.form['email'].strip().lower(); pw=request.form['password']
  with db() as c:
   if mode=='register':
    if len(pw)<8: error='Use at least 8 characters.'
    else:
     try: c.execute('INSERT INTO users(email,password,name) VALUES(?,?,?)',(email,generate_password_hash(pw),request.form['name'].strip()))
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
 if not session.get('uid'): return redirect('/auth/login')
 with db() as c:
  if request.method=='POST': c.execute('UPDATE users SET name=?,skills=?,education=? WHERE id=?',(request.form['name'],request.form['skills'],request.form['education'],session['uid']))
  u=c.execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone()
 return render_template('profile.html',u=u)
@app.post('/save/<job_id>')
def save(job_id):
 if not session.get('uid'): return redirect('/auth/login')
 with db() as c:
  if c.execute('SELECT 1 FROM saved WHERE user_id=? AND job_id=?',(session['uid'],job_id)).fetchone(): c.execute('DELETE FROM saved WHERE user_id=? AND job_id=?',(session['uid'],job_id))
  elif c.execute('SELECT 1 FROM jobs WHERE id=?',(job_id,)).fetchone(): c.execute('INSERT INTO saved VALUES(?,?)',(session['uid'],job_id))
 return redirect('/')
@app.get('/saved')
def saved_jobs():
 if not session.get('uid'): return redirect('/auth/login')
 with db() as c: jobs=c.execute('SELECT jobs.* FROM jobs JOIN saved ON jobs.id=saved.job_id WHERE saved.user_id=?',(session['uid'],)).fetchall()
 return render_template('index.html',jobs=jobs,saved={j['id'] for j in jobs},q='',source='',saved_page=True)
@app.post('/internal/import')
def ingest():
 token=os.environ.get('IMPORT_TOKEN','')
 if not token or not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+token): abort(401)
 from importer import store
 return {'imported':store(request.get_json(),DB)}
if __name__=='__main__': app.run(port=8000)

"""Classroom accounts. No email verification or real billing."""
import hashlib
import hmac
import html
import os
import re
import secrets
import time
from collections import deque
from threading import Lock
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from app.db import SessionLocal, get_db
from app.models import User, AccountCredential, AccountSession

router = APIRouter()
COOKIE = 'scanit_account_session'
TTL = 8 * 3600
ROUNDS = 600_000
attempts = deque(maxlen=100)
lock = Lock()

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ROUNDS).hex()

def secure_cookie(request):
    return os.getenv('SCANIT_SECURE_COOKIE') == '1' or request.url.scheme == 'https'

def rate_allowed(request):
    # Bounded per-process throttling for a small, single-instance demo.
    now = time.monotonic()
    ip = request.client.host if request.client else 'unknown'
    with lock:
        while attempts and attempts[0][0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 40 or sum(a[1] == ip for a in attempts) >= 10:
            return False
        attempts.append((now, ip))
        return True

def session_user(token):
    if not token or len(token) > 128:
        return None
    with SessionLocal() as db:
        session = db.get(AccountSession, digest(token))
        if session and session.expires_at > int(time.time()) and db.get(User, session.user_id):
            return session.user_id
    return None

class AccountGate:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive)
        path = scope['path']
        method = request.method
        async def no_cache(message):
            if message['type'] == 'http.response.start':
                headers = [(k,v) for k,v in message['headers'] if k.lower() not in (b'cache-control', b'x-frame-options', b'x-content-type-options')]
                headers += [(b'cache-control', b'no-store'), (b'x-frame-options', b'DENY'), (b'x-content-type-options', b'nosniff')]
                message['headers'] = headers
            await send(message)
        async def reply(response):
            await response(scope, receive, no_cache)
        if method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            host = request.headers.get('host','')
            if request.headers.get('sec-fetch-site') == 'cross-site' or (origin and urlsplit(origin).netloc.lower() != host.lower()):
                await reply(JSONResponse({'detail':'Cross-origin request blocked'}, status_code=403))
                return
        if method in ('GET','HEAD') and (path in ('/health','/icon.svg','/manifest.webmanifest','/sw.js') or path.startswith('/assets/')):
            await self.app(scope, receive, no_cache)
            return
        if path in ('/auth/login','/auth/register') and method in ('GET','POST'):
            await self.app(scope, receive, no_cache)
            return
        uid = await run_in_threadpool(session_user, request.cookies.get(COOKIE,''))
        if uid is None:
            if path == '/' and method == 'GET':
                await reply(RedirectResponse('/auth/login', status_code=303))
            else:
                await reply(JSONResponse({'detail':'Please sign in again.'}, status_code=401))
            return
        scope.setdefault('state', {})['account_user_id'] = uid
        # Extra defense for all existing user-scoped routes, including future handlers.
        if path.startswith('/api/users/'):
            requested = path.split('/')[3]
            if requested != str(uid):
                await reply(JSONResponse({'detail':'Account not found'}, status_code=404))
                return
        if path == '/api/users' or path == '/api/users/':
            await reply(JSONResponse({'detail':'Use account registration.'}, status_code=403))
            return
        if path.endswith('/admin-test') and method == 'POST' and not rate_allowed(request):
            await reply(JSONResponse({'detail':'Too many attempts. Try again in one minute.'}, status_code=429))
            return
        await self.app(scope, receive, no_cache)


def page(register=False, error='', notice='', status=200):
    title = 'Create your account' if register else 'Welcome back'
    endpoint = 'register' if register else 'login'
    other = '<a href="/auth/login">Already registered? Sign in</a>' if register else '<a href="/auth/register">New to ScanIT? Create an account</a>'
    name = '<label for="name">Full name</label><input id="name" name="name" autocomplete="name" required maxlength="80">' if register else ''
    confirm = '<label for="confirm">Confirm password</label><input id="confirm" name="confirm" type="password" autocomplete="new-password" required minlength="8" maxlength="128">' if register else ''
    autocomplete = 'new-password' if register else 'current-password'
    hint = '<small>Use at least 8 characters and a unique demo password.</small>' if register else ''
    action = 'Register' if register else 'Sign in'
    content = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#146c59"><link rel="icon" href="/icon.svg"><link rel="manifest" href="/manifest.webmanifest"><title>ScanIT | {title}</title>
<style>*{{box-sizing:border-box}}body{{margin:0;min-height:100dvh;display:grid;place-items:center;padding:24px;background:linear-gradient(145deg,#e5f4ec,#f7faf8);font:16px -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#173d32}}main{{width:100%;max-width:410px;text-align:center}}img{{width:68px;height:68px}}h1{{color:#146c59;margin:8px 0}}h2{{text-align:center;margin:0 0 16px}}.card{{background:white;border-radius:24px;padding:26px;text-align:left;box-shadow:0 12px 40px #146c5918}}label{{display:block;margin:15px 0 7px;font-size:14px;font-weight:600}}input{{width:100%;padding:13px;border:1px solid #cbdad2;border-radius:12px;font-size:16px}}input:focus{{outline:2px solid #146c59}}button{{cursor:pointer}}.submit{{width:100%;padding:14px;background:#146c59;color:white;border:0;border-radius:12px;font-size:16px;font-weight:600;margin:22px 0 12px}}.pw{{position:relative}}.pw input{{padding-right:70px}}.pw button{{position:absolute;right:10px;top:12px;background:none;border:0;color:#146c59}}small,p{{color:#526e63}}.error{{color:#a52222}}a{{color:#146c59;font-weight:600}}.center{{text-align:center}}footer{{font-size:12px;margin-top:20px;color:#526e63}}
html[data-scanit-theme="dark"] {{color-scheme:dark;background:#000000;}}
html[data-scanit-theme="dark"] body {{background:#000000;color:#f5f5f5;}}
html[data-scanit-theme="dark"] .card {{background:#171717;box-shadow:0 12px 40px #0003;}}
html[data-scanit-theme="dark"] h1,html[data-scanit-theme="dark"] a,html[data-scanit-theme="dark"] .pw button {{color:#8dd9bd;}}
html[data-scanit-theme="dark"] small,html[data-scanit-theme="dark"] p,html[data-scanit-theme="dark"] footer {{color:#bdbdbd;}}
html[data-scanit-theme="dark"] input,html[data-scanit-theme="dark"] select {{background:#000000;color:#f5f5f5;border-color:#444444;}}
html[data-scanit-theme="dark"] .error {{color:#ffb9b9;}}
html[data-scanit-theme="dark"] .submit {{background:#8dd9bd;color:#102e23;}}
html[data-scanit-theme="dark"] input:focus {{outline-color:#8dd9bd;}}
.auth-appearance {{display:flex;align-items:center;justify-content:center;gap:10px;margin:12px 0;}}
.auth-appearance label {{margin:0;font-size:13px;}}
.auth-appearance select {{font:inherit;font-size:14px;padding:8px 12px;border:1px solid #cbdad2;border-radius:10px;background:#fff;color:#173d32;}}
</style><script>(function(){{
  var key='scanit.appearance', mode='system';
  var mq=window.matchMedia('(prefers-color-scheme: dark)');
  function valid(v){{return ['system','light','dark'].indexOf(v)>=0;}}
  try{{var saved=localStorage.getItem(key);if(valid(saved))mode=saved;}}catch(e){{}}
  function apply(){{
    var dark=mode==='dark'||(mode==='system'&&mq.matches);
    document.documentElement.dataset.scanitTheme=dark?'dark':'light';
    var meta=document.querySelector('meta[name="theme-color"]');
    if(meta)meta.content=dark?'#000000':'#146c59';
    var select=document.getElementById('scanit-auth-appearance');
    if(select)select.value=mode;
  }}
  window.scanitGetAppearance=function(){{return mode;}};
  window.scanitSetAppearance=function(v){{if(!valid(v))return;mode=v;try{{localStorage.setItem(key,v);}}catch(e){{}}apply();}};
  if(mq.addEventListener)mq.addEventListener('change',apply);else if(mq.addListener)mq.addListener(apply);
  apply();
  document.addEventListener('DOMContentLoaded',function(){{
    var select=document.getElementById('scanit-auth-appearance');
    if(select){{select.value=mode;select.addEventListener('change',function(){{window.scanitSetAppearance(select.value);}});}}
    apply();
  }});
}})();</script></head><body><main><img src="/icon.svg" alt=""><h1>ScanIT</h1><p>Scan smart. Stay informed.</p><div class="auth-appearance"><label for="scanit-auth-appearance">Appearance</label><select id="scanit-auth-appearance"><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></div><section class="card"><h2>{title}</h2><p class="error" role="alert">{html.escape(error)}</p><p role="status">{html.escape(notice)}</p><form action="/auth/{endpoint}" method="post">{name}<label for="email">Email address</label><input id="email" name="email" type="email" autocomplete="email" required maxlength="254"><label for="password">Password</label><div class="pw"><input id="password" name="password" type="password" autocomplete="{autocomplete}" required maxlength="128"><button type="button" id="toggle">Show</button></div>{hint}{confirm}<button class="submit" type="submit">{action}</button></form><p class="center">{other}</p></section><footer>Classroom prototype. Use fictional profiles and a unique demo password.<br>Email verification and password recovery are not available.</footer></main><script>document.getElementById('toggle').onclick=function(){{const p=document.getElementById('password');p.type=p.type==='password'?'text':'password';this.textContent=p.type==='password'?'Show':'Hide';}};</script></body></html>'''
    return HTMLResponse(content, status_code=status)

@router.get('/auth/register', include_in_schema=False)
def register_page():
    return page(True)

@router.get('/auth/login', include_in_schema=False)
def login_page(registered: int = 0):
    return page(notice='Account created. Sign in to continue.' if registered == 1 else '')

@router.post('/auth/register', include_in_schema=False)
def register(request: Request, name: str = Form(..., max_length=80), email: str = Form(..., max_length=254), password: str = Form(..., max_length=128), confirm: str = Form(..., max_length=128), db: Session = Depends(get_db)):
    if not rate_allowed(request):
        return page(True, 'Too many attempts. Try again in one minute.', status=429)
    name, email = name.strip(), email.strip().casefold()
    if not name or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or len(email) > 254:
        return page(True, 'Enter a name and valid email address.', status=400)
    if len(password) < 8 or password != confirm:
        return page(True, 'Passwords must match and contain at least 8 characters.', status=400)
    salt = secrets.token_hex(16)
    hashed = password_hash(password, salt)
    try:
        user = User(display_name=name, plan='free')
        db.add(user)
        db.flush()
        db.add(AccountCredential(user_id=user.id, email=email, salt=salt, password_hash=hashed))
        db.commit()
    except IntegrityError:
        db.rollback()
        return page(True, 'Unable to register with that email. Try signing in.', status=409)
    return RedirectResponse('/auth/login?registered=1', status_code=303)

@router.post('/auth/login', include_in_schema=False)
def login(request: Request, email: str = Form(..., max_length=254), password: str = Form(..., max_length=128), db: Session = Depends(get_db)):
    if not rate_allowed(request):
        return page(error='Too many attempts. Try again in one minute.', status=429)
    credential = db.query(AccountCredential).filter_by(email=email.strip().casefold()).first()
    calculated = password_hash(password, credential.salt if credential else '00'*16)
    if not hmac.compare_digest(calculated, credential.password_hash if credential else '0'*64) or credential is None:
        return page(error='Incorrect email or password.', status=401)
    now = int(time.time())
    db.query(AccountSession).filter(AccountSession.expires_at <= now).delete(synchronize_session=False)
    old = request.cookies.get(COOKIE,'')
    if old and len(old) <= 128:
        db.query(AccountSession).filter_by(token_hash=digest(old)).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    db.add(AccountSession(token_hash=digest(token), user_id=credential.user_id, expires_at=now+TTL))
    db.commit()
    response = RedirectResponse('/', status_code=303)
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, secure=secure_cookie(request), samesite='strict', path='/')
    return response

@router.get('/auth/session', include_in_schema=False)
def session(request: Request):
    return {'user_id': request.state.account_user_id}

@router.post('/auth/logout', include_in_schema=False)
def logout(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE,'')
    if token:
        db.query(AccountSession).filter_by(token_hash=digest(token)).delete(synchronize_session=False)
        db.commit()
    response = RedirectResponse('/auth/login', status_code=303)
    response.delete_cookie(COOKIE, path='/', httponly=True, secure=secure_cookie(request), samesite='strict')
    return response

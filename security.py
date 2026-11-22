"""Autenticación local, tokens CSRF y cuentas del prototipo. Sin dependencias."""
import hashlib
import hmac
import os
import secrets
import time
from http.cookies import SimpleCookie
from database import connect, ValidationError

SESSIONS = {}
SESSION_LIFETIME = 8 * 60 * 60


def init_users(db):
    with connect(db) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            clave_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK(rol IN ('administrador','operador')),
            activo INTEGER NOT NULL DEFAULT 1 CHECK(activo IN (0,1))
        )''')


def password_hash(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ':' + digest.hex()


def check_password(password, stored):
    try:
        salt, expected = stored.split(':', 1)
        digest = hashlib.scrypt(password.encode('utf-8'), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


def add_user(db, username, password, role='operador'):
    username = username.strip().lower()
    if len(username) < 3 or len(username) > 40 or not all(c.isascii() and (c.isalnum() or c in '._-') for c in username):
        raise ValidationError('El usuario debe tener 3 a 40 caracteres (letras, números, punto, guion).')
    if len(password) < 10 or len(password) > 128:
        raise ValidationError('La contraseña debe tener entre 10 y 128 caracteres.')
    if role not in ('administrador','operador'):
        raise ValidationError('Rol no válido.')
    with connect(db) as con:
        try:
            con.execute('INSERT INTO usuarios(usuario,clave_hash,rol) VALUES(?,?,?)', (username,password_hash(password),role))
        except Exception as exc:
            if 'UNIQUE' in str(exc):
                raise ValidationError('Ese nombre de usuario ya existe.') from exc
            raise


def auth_user(db, username, password):
    with connect(db) as con:
        row = con.execute('SELECT * FROM usuarios WHERE usuario=? AND activo=1', (username.strip().lower(),)).fetchone()
    if row and check_password(password, row['clave_hash']):
        return dict(row)
    return None


def users(db):
    with connect(db) as con:
        return con.execute('SELECT id, usuario, rol, activo FROM usuarios ORDER BY id').fetchall()


def change_user_status(db, user_id, active, current_user_id):
    if user_id == current_user_id and not active:
        raise ValidationError('No puedes desactivar tu propia cuenta.')
    with connect(db) as con:
        target=con.execute('SELECT id FROM usuarios WHERE id=?',(user_id,)).fetchone()
        if target is None: raise ValidationError('Usuario no encontrado.')
        con.execute('UPDATE usuarios SET activo=? WHERE id=?', (int(bool(active)),user_id))


def create_session(user):
    token=secrets.token_urlsafe(32)
    SESSIONS[token]={'uid':user['id'],'csrf':secrets.token_urlsafe(32),'expires':time.time()+SESSION_LIFETIME}
    return token


def get_session(handler, db):
    cookie=SimpleCookie()
    try: cookie.load(handler.headers.get('Cookie',''))
    except Exception: return None, None
    morsel=cookie.get('fg_session')
    if not morsel: return None, None
    token=morsel.value
    sess=SESSIONS.get(token)
    if not sess or sess['expires']<time.time():
        SESSIONS.pop(token,None)
        return None,None
    with connect(db) as con:
        row=con.execute('SELECT id,usuario,rol,activo FROM usuarios WHERE id=?',(sess['uid'],)).fetchone()
    if not row or not row['activo']:
        SESSIONS.pop(token,None)
        return None,None
    return dict(row),sess


def clear_session(handler):
    cookie=SimpleCookie()
    try:cookie.load(handler.headers.get('Cookie',''))
    except Exception:return
    if cookie.get('fg_session'):
        SESSIONS.pop(cookie['fg_session'].value,None)

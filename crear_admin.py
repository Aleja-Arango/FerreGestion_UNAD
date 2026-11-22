"""Ejecutar una vez con `python crear_admin.py` para crear el primer administrador."""
import getpass
from database import DEFAULT_DB, setup_db, connect
from security import init_users, add_user

if __name__ == '__main__':
    setup_db(DEFAULT_DB)
    init_users(DEFAULT_DB)
    with connect(DEFAULT_DB) as con:
        count = con.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0]
    if count:
        print('Ya existen usuarios. El administrador puede crear más desde el sistema.')
    else:
        print('Crear administrador para uso LOCAL. No compartas la contraseña.')
        username=input('Nombre de usuario (mínimo 3 caracteres): ').strip()
        password=getpass.getpass('Contraseña (mínimo 10 caracteres): ')
        confirm=getpass.getpass('Repetir contraseña: ')
        if password != confirm:
            raise SystemExit('Las contraseñas no coinciden.')
        add_user(DEFAULT_DB,username,password,'administrador')
        print('Administrador creado. Ya puedes iniciar el servidor con python app.py')

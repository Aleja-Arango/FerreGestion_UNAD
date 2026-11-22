import tempfile, unittest
from pathlib import Path
from database import setup_db,ValidationError,connect
from security import init_users,add_user,auth_user,change_user_status,password_hash,check_password

class Seguridad(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/'test.db'
        setup_db(self.db);init_users(self.db)
        add_user(self.db,'admin','clave-local-segura','administrador')
    def tearDown(self):self.tmp.cleanup()
    def test_login_correcto_e_incorrecto(self):
        self.assertEqual(auth_user(self.db,'admin','clave-local-segura')['rol'],'administrador')
        self.assertIsNone(auth_user(self.db,'admin','mala'))
    def test_no_almacena_clave_plana(self):
        with connect(self.db) as con:
            actual=con.execute('SELECT clave_hash FROM usuarios WHERE usuario=?',('admin',)).fetchone()[0]
        self.assertNotIn('clave-local-segura',actual)
        self.assertTrue(check_password('clave-local-segura',actual))
    def test_no_desactivar_propia_cuenta(self):
        with self.assertRaises(ValidationError):change_user_status(self.db,1,False,1)
    def test_no_usuario_duplicado(self):
        with self.assertRaises(ValidationError):add_user(self.db,'admin','otra-clave-segura','operador')

if __name__=='__main__':unittest.main()

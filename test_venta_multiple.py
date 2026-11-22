import tempfile,unittest
from pathlib import Path
from database import setup_db,add_product,register_multi_sale,get_stock,ValidationError,connect

class VentaMultiple(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/'pruebas.db';setup_db(self.db)
  self.a=add_product(self.db,'Martillo','H',2500000,20)
  self.b=add_product(self.db,'Tornillo','F',10000,5)
 def tearDown(self):self.temp.cleanup()
 def test_multiproducto_valida(self):
  register_multi_sale(self.db,[(self.a,5),(self.b,2)])
  self.assertEqual(get_stock(self.db,self.a),15)
  self.assertEqual(get_stock(self.db,self.b),3)
  with connect(self.db) as con:self.assertEqual(con.execute('SELECT COUNT(*) FROM detalle_ventas').fetchone()[0],2)
 def test_multiproducto_rechazada_atomica(self):
  with self.assertRaises(ValidationError):register_multi_sale(self.db,[(self.a,3),(self.b,20)])
  self.assertEqual(get_stock(self.db,self.a),20)
  self.assertEqual(get_stock(self.db,self.b),5)
  with connect(self.db) as con:self.assertEqual(con.execute('SELECT COUNT(*) FROM ventas').fetchone()[0],0)
 def test_repetidos_suma_cantidades(self):
  with self.assertRaises(ValidationError):register_multi_sale(self.db,[(self.b,4),(self.b,4)])
  self.assertEqual(get_stock(self.db,self.b),5)

if __name__=='__main__':unittest.main()

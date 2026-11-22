"""Ejecutar: python -m unittest -v test_prototipo.py"""
import tempfile
import unittest
from pathlib import Path
from database import init_db, add_product, register_sale, get_stock, list_sales, ValidationError

class FlujoVentaInventario(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/'pruebas.db'
        init_db(self.db)
        self.product=add_product(self.db,'Martillo','Herramientas',1500000,20)

    def tearDown(self):
        self.tmp.cleanup()

    def test_venta_con_saldo_suficiente(self):
        sale_id=register_sale(self.db,self.product,5)
        self.assertGreater(sale_id,0)
        self.assertEqual(get_stock(self.db,self.product),15)
        self.assertEqual(len(list_sales(self.db)),1)

    def test_venta_con_saldo_insuficiente(self):
        register_sale(self.db,self.product,5)
        with self.assertRaisesRegex(ValidationError,'Existencias insuficientes'):
            register_sale(self.db,self.product,18)
        self.assertEqual(get_stock(self.db,self.product),15)
        self.assertEqual(len(list_sales(self.db)),1)

    def test_cantidad_no_valida(self):
        with self.assertRaises(ValidationError):
            register_sale(self.db,self.product,0)
        self.assertEqual(get_stock(self.db,self.product),20)

if __name__=='__main__':
    unittest.main()

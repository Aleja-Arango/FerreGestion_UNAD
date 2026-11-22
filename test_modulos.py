import tempfile, unittest
from pathlib import Path
from database import (setup_db,add_product,update_product,adjust_stock,get_stock,
                      create_order,deliver_order,list_orders,sales_summary,register_sale,ValidationError)

class ModulosNuevos(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/'test.db'
        setup_db(self.db)
        self.p=add_product(self.db,'Martillo','Herramientas',2500000,20)
    def tearDown(self): self.tmp.cleanup()
    def test_edicion_producto_y_ajustes(self):
        update_product(self.db,self.p,'Martillo acero','Herramientas',2700000)
        adjust_stock(self.db,self.p,'entrada',5)
        self.assertEqual(get_stock(self.db,self.p),25)
        adjust_stock(self.db,self.p,'salida',3)
        self.assertEqual(get_stock(self.db,self.p),22)
    def test_salida_invalida_no_modifica_saldo(self):
        with self.assertRaisesRegex(ValidationError,'No hay existencias'):
            adjust_stock(self.db,self.p,'salida',25)
        self.assertEqual(get_stock(self.db,self.p),20)
    def test_pedido_y_entrega(self):
        order=create_order(self.db,'Cliente prueba',self.p,2)
        self.assertEqual(list_orders(self.db)[0]['estado'],'pendiente')
        deliver_order(self.db,order)
        self.assertEqual(list_orders(self.db)[0]['estado'],'entregado')
        self.assertEqual(get_stock(self.db,self.p),20)
        with self.assertRaises(ValidationError): deliver_order(self.db,order)
    def test_reporte(self):
        register_sale(self.db,self.p,2)
        summary=sales_summary(self.db)
        self.assertEqual(summary['n'],1)
        self.assertEqual(summary['total'],5000000)
    def test_migracion_sin_borrar_datos(self):
        setup_db(self.db)
        self.assertEqual(get_stock(self.db,self.p),20)

if __name__=='__main__': unittest.main()

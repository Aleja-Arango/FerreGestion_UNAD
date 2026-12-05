"""Reglas de negocio y almacenamiento del prototipo académico."""
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent / 'ferreteria.db'


class ValidationError(Exception):
    pass


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect(db_path=DEFAULT_DB):
    con = sqlite3.connect(
        str(db_path),
        timeout=10,
        isolation_level=None,
        factory=ClosingConnection
    )
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con


def init_db(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        con.executescript('''
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL DEFAULT 'General',
                precio_centavos INTEGER NOT NULL CHECK (precio_centavos >= 0),
                existencias INTEGER NOT NULL CHECK (existencias >= 0)
            );
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                total_centavos INTEGER NOT NULL CHECK (total_centavos >= 0)
            );
            CREATE TABLE IF NOT EXISTS detalle_ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER NOT NULL REFERENCES ventas(id),
                producto_id INTEGER NOT NULL REFERENCES productos(id),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                precio_unitario_centavos INTEGER NOT NULL CHECK (precio_unitario_centavos >= 0)
            );
            CREATE TABLE IF NOT EXISTS movimientos_inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL REFERENCES productos(id),
                tipo TEXT NOT NULL CHECK (tipo IN ('entrada','salida_venta')),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                venta_id INTEGER REFERENCES ventas(id),
                fecha TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        ''')


def add_product(db_path, name, category, price_centavos, stock):
    name = str(name).strip()
    category = str(category).strip() or 'General'
    if not name or len(name) > 100 or len(category) > 80:
        raise ValidationError('Indica un nombre y una categoría válidos.')
    if not isinstance(price_centavos, int) or price_centavos < 0:
        raise ValidationError('El precio debe ser válido y no negativo.')
    if not isinstance(stock, int) or stock < 0:
        raise ValidationError('Las existencias no pueden ser negativas.')
    with connect(db_path) as con:
        con.execute('BEGIN IMMEDIATE')
        cursor = con.execute('INSERT INTO productos(nombre,categoria,precio_centavos,existencias) VALUES(?,?,?,?)', (name,category,price_centavos,stock))
        if stock:
            con.execute('INSERT INTO movimientos_inventario(producto_id,tipo,cantidad) VALUES(?,?,?)', (cursor.lastrowid,'entrada',stock))
        con.commit()
        return cursor.lastrowid


def register_sale(db_path, product_id, quantity):
    if not isinstance(product_id, int) or not isinstance(quantity, int) or quantity <= 0:
        raise ValidationError('Selecciona un producto y una cantidad positiva.')
    con = connect(db_path)
    try:
        con.execute('BEGIN IMMEDIATE')
        product = con.execute('SELECT * FROM productos WHERE id=?', (product_id,)).fetchone()
        if product is None:
            raise ValidationError('El producto no existe.')
        if product['existencias'] < quantity:
            raise ValidationError(f"Existencias insuficientes: hay {product['existencias']} unidad(es) disponible(s). No se registró la venta.")
        total = product['precio_centavos'] * quantity
        sale = con.execute('INSERT INTO ventas(total_centavos) VALUES(?)',(total,))
        con.execute('INSERT INTO detalle_ventas(venta_id,producto_id,cantidad,precio_unitario_centavos) VALUES(?,?,?,?)',
                    (sale.lastrowid, product_id, quantity, product['precio_centavos']))
        con.execute('UPDATE productos SET existencias=existencias-? WHERE id=?', (quantity,product_id))
        con.execute('INSERT INTO movimientos_inventario(producto_id,tipo,cantidad,venta_id) VALUES(?,?,?,?)',
                    (product_id,'salida_venta',quantity,sale.lastrowid))
        con.commit()
        return sale.lastrowid
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def list_products(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        return con.execute('SELECT * FROM productos ORDER BY nombre COLLATE NOCASE').fetchall()


def list_sales(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        return con.execute('''SELECT v.id,v.fecha,v.total_centavos,d.cantidad,p.nombre
             FROM ventas v JOIN detalle_ventas d ON d.venta_id=v.id
             JOIN productos p ON p.id=d.producto_id ORDER BY v.id DESC LIMIT 30''').fetchall()


def get_stock(db_path, product_id):
    with connect(db_path) as con:
        result = con.execute('SELECT existencias FROM productos WHERE id=?',(product_id,)).fetchone()
        return None if result is None else result['existencias']

# Incremento 2: gestiones complementarias. CREATE IF NOT EXISTS conserva tablas previas.
def init_additions(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS pedidos (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          cliente TEXT NOT NULL,
          fecha TEXT NOT NULL DEFAULT (datetime('now','localtime')),
          estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','entregado')),
          fecha_entrega TEXT
        );
        CREATE TABLE IF NOT EXISTS detalle_pedidos (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
          producto_id INTEGER NOT NULL REFERENCES productos(id),
          cantidad INTEGER NOT NULL CHECK(cantidad>0)
        );
        ''')

def update_product(db_path, product_id, name, category, price_centavos):
    name=str(name).strip(); category=str(category).strip() or 'General'
    if not name or len(name)>100 or len(category)>80 or type(price_centavos) is not int or price_centavos<0:
        raise ValidationError('Datos de producto no válidos.')
    with connect(db_path) as con:
        cur=con.execute('UPDATE productos SET nombre=?,categoria=?,precio_centavos=? WHERE id=?', (name,category,price_centavos,product_id))
        if not cur.rowcount:
            raise ValidationError('No se encontró el producto.')

def adjust_stock(db_path, product_id, kind, quantity):
    if kind not in ('entrada','salida') or type(quantity) is not int or quantity<=0:
        raise ValidationError('Indica un movimiento y una cantidad positiva.')
    con=connect(db_path)
    try:
        con.execute('BEGIN IMMEDIATE')
        product=con.execute('SELECT existencias FROM productos WHERE id=?',(product_id,)).fetchone()
        if product is None: raise ValidationError('Producto no encontrado.')
        if kind=='salida' and product['existencias']<quantity:
            raise ValidationError('No hay existencias suficientes para esta salida.')
        delta=quantity if kind=='entrada' else -quantity
        con.execute('UPDATE productos SET existencias=existencias+? WHERE id=?',(delta,product_id))
        # La tabla original admite únicamente entrada y salida_venta. Ampliamos el CHECK al migrar
        # usando una nueva tabla de ajustes, sin tocar datos ni restricciones originales.
        con.execute('INSERT INTO ajustes_inventario(producto_id,tipo,cantidad) VALUES(?,?,?)',(product_id,kind,quantity))
        con.commit()
    except Exception:
        con.rollback(); raise
    finally:
        con.close()

def init_adjustments(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS ajustes_inventario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL REFERENCES productos(id),
            tipo TEXT NOT NULL CHECK(tipo IN ('entrada','salida')),
            cantidad INTEGER NOT NULL CHECK(cantidad > 0),
            fecha TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )''')

def create_order(db_path, customer, product_id, quantity):
    customer=str(customer).strip()
    if not customer or len(customer)>100 or type(product_id) is not int or type(quantity) is not int or quantity<=0:
        raise ValidationError('Completa el cliente, producto y cantidad válida.')
    con=connect(db_path)
    try:
        con.execute('BEGIN IMMEDIATE')
        if not con.execute('SELECT id FROM productos WHERE id=?',(product_id,)).fetchone():
            raise ValidationError('Producto no encontrado.')
        order=con.execute('INSERT INTO pedidos(cliente) VALUES(?)',(customer,))
        con.execute('INSERT INTO detalle_pedidos(pedido_id,producto_id,cantidad) VALUES(?,?,?)', (order.lastrowid,product_id,quantity))
        con.commit()
        return order.lastrowid
    except Exception:
        con.rollback(); raise
    finally:
        con.close()

def deliver_order(db_path, order_id):
    con=connect(db_path)
    try:
        con.execute('BEGIN IMMEDIATE')
        order=con.execute('SELECT estado FROM pedidos WHERE id=?',(order_id,)).fetchone()
        if order is None: raise ValidationError('Pedido inexistente.')
        if order['estado']=='entregado': raise ValidationError('El pedido ya fue entregado.')
        # Esta versión registra entrega; no reserva ni descuenta stock para evitar doble descuento
        # al combinar pedidos con el flujo independiente de ventas.
        con.execute("UPDATE pedidos SET estado='entregado',fecha_entrega=datetime('now','localtime') WHERE id=?",(order_id,))
        con.commit()
    except Exception:
        con.rollback(); raise
    finally:
        con.close()

def list_orders(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        return con.execute('''SELECT p.id,p.cliente,p.fecha,p.estado,p.fecha_entrega,
                  d.cantidad, pr.nombre AS producto FROM pedidos p
                  JOIN detalle_pedidos d ON d.pedido_id=p.id
                  JOIN productos pr ON pr.id=d.producto_id ORDER BY p.id DESC LIMIT 100''').fetchall()

def sales_summary(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        return con.execute('SELECT COUNT(*) AS n,COALESCE(SUM(total_centavos),0) AS total FROM ventas').fetchone()

def setup_db(db_path=DEFAULT_DB):
    init_db(db_path)
    init_additions(db_path)
    init_adjustments(db_path)


def get_product(db_path, product_id):
    with connect(db_path) as con:
        return con.execute('SELECT * FROM productos WHERE id=?',(product_id,)).fetchone()

def list_movements(db_path=DEFAULT_DB):
    with connect(db_path) as con:
        return con.execute("""SELECT m.fecha,m.tipo,m.cantidad,p.nombre FROM movimientos_inventario m JOIN productos p ON p.id=m.producto_id
                UNION ALL SELECT a.fecha,('ajuste_'||a.tipo),a.cantidad,p.nombre FROM ajustes_inventario a JOIN productos p ON p.id=a.producto_id
                ORDER BY fecha DESC LIMIT 100""").fetchall()

def change_password(db_path,user_id,old_password,new_password):
    from security import check_password,password_hash
    if len(new_password)<10 or len(new_password)>128:
        raise ValidationError('La nueva contraseña debe tener entre 10 y 128 caracteres.')
    with connect(db_path) as con:
        row=con.execute('SELECT clave_hash FROM usuarios WHERE id=?',(user_id,)).fetchone()
        if row is None or not check_password(old_password,row['clave_hash']):
            raise ValidationError('La contraseña actual no es correcta.')
        con.execute('UPDATE usuarios SET clave_hash=? WHERE id=?',(password_hash(new_password),user_id))


def register_multi_sale(db_path, items):
    """Registra una venta de varios productos y su inventario en una transacción."""
    if not items:
        raise ValidationError('Selecciona al menos un producto.')
    totals={}
    for product_id, quantity in items:
        if type(product_id) is not int or type(quantity) is not int or quantity<=0:
            raise ValidationError('Productos y cantidades deben ser válidos.')
        totals[product_id]=totals.get(product_id,0)+quantity
    con=connect(db_path)
    try:
        con.execute('BEGIN IMMEDIATE')
        amounts=[]
        grand_total=0
        for product_id,quantity in totals.items():
            product=con.execute('SELECT * FROM productos WHERE id=?',(product_id,)).fetchone()
            if product is None:
                raise ValidationError('Uno de los productos no existe.')
            if product['existencias']<quantity:
                raise ValidationError(f"Existencias insuficientes para {product['nombre']}: hay {product['existencias']} unidad(es). No se registró la venta.")
            grand_total+=product['precio_centavos']*quantity
            amounts.append((product_id,quantity,product['precio_centavos']))
        cursor=con.execute('INSERT INTO ventas(total_centavos) VALUES(?)',(grand_total,))
        for pid,qty,price in amounts:
            con.execute('INSERT INTO detalle_ventas(venta_id,producto_id,cantidad,precio_unitario_centavos) VALUES(?,?,?,?)',(cursor.lastrowid,pid,qty,price))
            con.execute('UPDATE productos SET existencias=existencias-? WHERE id=?',(qty,pid))
            con.execute('INSERT INTO movimientos_inventario(producto_id,tipo,cantidad,venta_id) VALUES(?,?,?,?)',(pid,'salida_venta',qty,cursor.lastrowid))
        con.commit()
        return cursor.lastrowid
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

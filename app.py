"""Servidor web local. Prototipo funcional Fase 4 - UNAD"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, urlencode
from html import escape
from pathlib import Path
from decimal import Decimal, InvalidOperation
import os
import re
import hmac
from security import init_users, auth_user, users, add_user, change_user_status, create_session, get_session, clear_session
from database import list_movements,change_password,connect,register_multi_sale

from database import DEFAULT_DB, ValidationError, setup_db, add_product, register_sale, list_products, list_sales, update_product, adjust_stock, create_order, deliver_order, list_orders, sales_summary

BASE = Path(__file__).resolve().parent
HOST, PORT = '127.0.0.1', int(os.environ.get('PORT', '8000'))


def money(centavos):
    return '$' + format(centavos // 100, ',').replace(',', '.') + (','+str(centavos % 100).zfill(2) if centavos % 100 else '')


def page(title, content, note='', error=False, user=None, csrf=''):
    msg = f'<div class="alert {"bad" if error else "good"}" role="status">{escape(note)}</div>' if note else ''
    if csrf:
        content = re.sub(r'(<form\b[^>]*method="post"[^>]*>)', lambda m: m.group(1)+f'<input type="hidden" name="csrf" value="{escape(csrf)}">', content, flags=re.I)
    username=escape(user['usuario']) if user else ''
    adminlink='<a href="/usuarios">♙ &nbsp;Usuarios</a>' if user and user['rol']=='administrador' else ''
    return f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)} · Ferretería</title><link rel="stylesheet" href="/static/style.css"></head><body><div class="layout"><aside><div class="brand">▦ <span>FerreGestión</span></div><p class="aside-desc">Acacias Meta</p><nav><a href="/">◫ &nbsp;Panel principal</a><a href="/productos">▤ &nbsp;Productos e inventario</a><a href="/ventas">▧ &nbsp;Registrar venta</a><a href="/historial">◷ &nbsp;Historial de ventas</a><a href="/pedidos">▤ &nbsp;Pedidos y entregas</a><a href="/reportes">◫ &nbsp;Reportes y alertas</a><a href="/movimientos">↕ &nbsp;Movimientos</a>{adminlink}<a href="/cuenta">⚿ &nbsp;Mi cuenta</a></nav><div class="aside-footer">By Alejandra Arango & Jhoan Roa</div></aside><main><div class="top"><span>Ferretería / {escape(title)}</span><span class="local">● Local · {username} ({escape(user["rol"]) if user else ""})</span></div><h1>{escape(title)}</h1>{msg}{content}</main></div><script>function filtrarProductos(v){{document.querySelectorAll('#inventario-listado tbody tr').forEach(function(row){{row.hidden = !row.textContent.toLowerCase().includes(v.toLowerCase());}});}}</script></body></html>'''


def login_page(note=''):
    msg=f'<p class="alert bad">{escape(note)}</p>' if note else ''
    return f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Iniciar sesión · FerreGestión</title><link rel="stylesheet" href="/static/style.css"></head><body class="login-screen"><main class="login-card"><h1>▦ FerreGestión</h1><p>Acacías, Meta · Acceso al sistema</p>{msg}<form action="/ingresar" method="post" class="form"><label>Usuario<input name="usuario" required maxlength="40" autocomplete="username"></label><label>Contraseña<input name="clave" type="password" required autocomplete="current-password"></label><button class="btn" type="submit">Ingresar</button></form></main></body></html>'''


def products_table(products):
    rows = ''.join(f'<tr><td><strong>{escape(p["nombre"])}</strong><small>{escape(p["categoria"])}</small></td><td>{money(p["precio_centavos"])}</td><td><span class="pill {"low" if p["existencias"]<=3 else "ok"}">{p["existencias"]} unidades</span></td></tr>' for p in products)
    return '<div class="table-wrap"><table><thead><tr><th>Producto</th><th>Precio</th><th>Existencias</th></tr></thead><tbody>'+(rows or '<tr><td colspan="3">No hay productos registrados todavía.</td></tr>')+'</tbody></table></div>'


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type='text/html; charset=utf-8'):
        data = body.encode('utf-8') if isinstance(body,str) else body
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, path, message='', error=False, cookie=None):
        params = urlencode({'msg': message, 'error': '1' if error else '0'}) if message else ''
        self.send_response(303)
        self.send_header('Location',path+('?' + params if params else ''))
        if cookie is not None: self.send_header('Set-Cookie', cookie)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        note = query.get('msg',[''])[0]
        error = query.get('error',['0'])[0]=='1'
        if parsed.path == '/static/style.css':
            self.respond(200, (BASE/'static/style.css').read_bytes(),'text/css; charset=utf-8')
            return
        user, sess = get_session(self,DEFAULT_DB)
        if parsed.path == '/ingresar':
            self.respond(200,login_page(note))
            return
        if user is None:
            self.redirect('/ingresar')
            return
        self._user,self._csrf=user,sess['csrf']
        products = list_products()
        if parsed.path == '/':
            stock = sum(p['existencias'] for p in products)
            sales = sales_summary()
            content = f'''<p class="lead">Control de productos, existencias y ventas en un solo lugar.</p><div class="stats"><article><span>Productos registrados</span><b>{len(products)}</b></article><article><span>Unidades disponibles</span><b>{stock}</b></article><article><span>Ventas registradas</span><b>{sales["n"]}</b></article></div><section class="panel"><h2>Comienza por aquí</h2><p>Registra un producto, realiza una venta y comprueba cómo cambia el inventario.</p><div class="buttons"><a class="btn" href="/productos">Administrar productos</a><a class="btn secondary" href="/ventas">Registrar venta</a></div></section>'''
            self.respond(200,page('Panel principal',content,note,error,user,sess['csrf']))
        elif parsed.path == '/productos':
            content='''<p class="lead">Registra productos y consulta la existencia actual de cada uno.</p><section class="panel"><h2>Nuevo producto</h2><form action="/productos" method="post" class="form"><label>Nombre del producto<input name="nombre" required maxlength="100" placeholder="Ej. Martillo" /></label><label>Categoría<input name="categoria" maxlength="80" placeholder="Ej. Herramientas" /></label><label>Precio (COP)<input name="precio" type="number" min="0" step="0.01" required placeholder="15000" /></label><label>Existencias iniciales<input name="existencias" type="number" min="0" step="1" required placeholder="20" /></label><button class="btn" type="submit">Guardar producto</button></form></section><section class="panel"><h2>Inventario actual</h2><label>Filtrar por producto o categoría<input type="search" id="buscar-producto" placeholder="Escribe para buscar..." oninput="filtrarProductos(this.value)"></label><div id="inventario-listado">'''+products_table(products)+'''</div></section><section class="panel"><h2>Editar producto</h2><form class="form" action="/editar-producto" method="post"><label>Producto<select name="producto_id" required><option value="">Seleccionar</option>'''+''.join(f'<option value="{p["id"]}">{escape(p["nombre"])} (#{p["id"]})</option>' for p in products)+'''</select></label><label>Nuevo nombre<input name="nombre" required maxlength="100"></label><label>Categoría<input name="categoria" maxlength="80"></label><label>Nuevo precio (COP)<input name="precio" type="number" min="0" step="0.01" required></label><button class="btn" type="submit">Guardar cambios</button></form></section><section class="panel"><h2>Registrar entrada o salida de inventario</h2><form class="form" action="/ajustar-inventario" method="post"><label>Producto<select name="producto_id" required><option value="">Seleccionar</option>'''+''.join(f'<option value="{p["id"]}">{escape(p["nombre"])} (existencias: {p["existencias"]})</option>' for p in products)+'''</select></label><label>Tipo<select name="tipo"><option value="entrada">Entrada de mercancía</option><option value="salida">Salida / ajuste manual</option></select></label><label>Cantidad<input name="cantidad" type="number" min="1" required></label><button class="btn" type="submit">Registrar movimiento</button></form></section>'''
            self.respond(200,page('Productos e inventario',content,note,error,user,sess['csrf']))
        elif parsed.path == '/ventas':
            options = ''.join(f'<option value="{p["id"]}">{escape(p["nombre"])} · {p["existencias"]} disponible(s) · {money(p["precio_centavos"])}</option>' for p in products)
            content='''<p class="lead">Cada venta confirmada se guarda y descuenta existencias automáticamente.</p><section class="panel"><h2>Registrar venta</h2><form action="/ventas" method="post" class="form"><label>Producto<select name="producto_id" required><option value="">Selecciona un producto</option>'''+options+'''</select></label><label>Cantidad<input name="cantidad" type="number" min="1" step="1" required placeholder="5"></label><button class="btn" type="submit">Confirmar venta</button></form></section><div class="hint">Si intentas vender más unidades de las disponibles, la operación se rechaza y no se altera el saldo.</div>'''
            content+='<section class="panel"><h2>Venta con varios productos</h2><p>Selecciona hasta cuatro artículos (se sumarán cantidades si repites un producto).</p><form method="post" action="/venta-multiple" class="form">'
            for n in range(1,5):
                content+=f'<label>Producto {n}<select name="producto_{n}"><option value="">— Sin seleccionar —</option>'+options+f'</select></label><label>Cantidad {n}<input type="number" name="cantidad_{n}" min="1" step="1" placeholder="1"></label>'
            content+='<button class="btn" type="submit">Confirmar venta de varios artículos</button></form></section>'
            self.respond(200,page('Registrar venta',content,note,error,user,sess['csrf']))
        elif parsed.path == '/historial':
            sales=list_sales()
            rows=''.join(f'<tr><td>#{v["id"]}</td><td>{escape(v["fecha"])}</td><td>{escape(v["nombre"])}</td><td>{v["cantidad"]}</td><td>{money(v["total_centavos"])}</td></tr>' for v in sales)
            content='<p class="lead">Últimas 30 ventas registradas.</p><section class="panel"><div class="table-wrap"><table><thead><tr><th>Venta</th><th>Fecha</th><th>Producto</th><th>Cantidad</th><th>Total</th></tr></thead><tbody>'+(rows or '<tr><td colspan="5">No hay ventas registradas.</td></tr>')+'</tbody></table></div></section>'
            self.respond(200,page('Historial de ventas',content,note,error,user,sess['csrf']))
        elif parsed.path == '/pedidos':
            options=''.join(f'<option value="{p["id"]}">{escape(p["nombre"])} · {p["existencias"]} disponibles</option>' for p in products)
            orders=list_orders()
            rows=''.join(f'''<tr><td>#{o["id"]}</td><td>{escape(o["cliente"])}</td><td>{escape(o["producto"])}</td><td>{o["cantidad"]}</td><td>{escape(o["estado"])}</td><td>{escape(o["fecha_entrega"] or "—")}</td><td>{f'<form method="post" action="/entregar"><input type="hidden" name="pedido_id" value="{o["id"]}"><button class="btn" type="submit">Marcar entregado</button></form>' if o["estado"]=='pendiente' else '✓'}</td></tr>''' for o in orders)
            content='''<p class="lead">Registro y seguimiento de pedidos. En esta versión los pedidos no reservan inventario ni registran ventas automáticamente.</p><section class="panel"><h2>Nuevo pedido</h2><form action="/pedidos" method="post" class="form"><label>Referencia de cliente (usar datos de prueba)<input name="cliente" maxlength="100" required placeholder="Cliente de prueba"></label><label>Producto<select name="producto_id" required><option value="">Seleccionar</option>'''+options+'''</select></label><label>Cantidad<input name="cantidad" type="number" min="1" required></label><button class="btn" type="submit">Guardar pedido</button></form></section><section class="panel"><h2>Pedidos registrados</h2><div class="table-wrap"><table><thead><tr><th>#</th><th>Cliente</th><th>Producto</th><th>Cantidad</th><th>Estado</th><th>Fecha entrega</th><th>Acción</th></tr></thead><tbody>'''+(rows or '<tr><td colspan="7">Sin pedidos</td></tr>')+'''</tbody></table></div></section>'''
            self.respond(200,page('Pedidos y entregas',content,note,error,user,sess['csrf']))
        elif parsed.path == '/reportes':
            summary=sales_summary()
            low=[p for p in products if p['existencias']<=3]
            rows=''.join(f'<tr><td>{escape(p["nombre"])}</td><td>{p["existencias"]}</td></tr>' for p in low)
            content=f'''<p class="lead">Resumen de ventas y alertas básicas de existencias.</p><div class="stats"><article><span>Ventas confirmadas</span><b>{summary["n"]}</b></article><article><span>Valor total de ventas</span><b>{money(summary["total"])}</b></article><article><span>Productos con stock bajo (≤3)</span><b>{len(low)}</b></article></div><section class="panel"><h2>Alerta de inventario</h2><p>Umbral demostrativo fijo: 3 unidades.</p><div class="table-wrap"><table><thead><tr><th>Producto</th><th>Existencias</th></tr></thead><tbody>'''+(rows or '<tr><td colspan="2">Sin productos con stock bajo.</td></tr>')+'</tbody></table></div></section>'
            self.respond(200,page('Reportes y alertas',content,note,error,user,sess['csrf']))
        elif parsed.path == '/movimientos':
            rows=''.join(f'<tr><td>{escape(m["fecha"])}</td><td>{escape(m["nombre"])}</td><td>{escape(m["tipo"])}</td><td>{m["cantidad"]}</td></tr>' for m in list_movements())
            content='<p class="lead">Entradas, ajustes y salidas originadas por ventas.</p><section class="panel"><div class="table-wrap"><table><thead><tr><th>Fecha</th><th>Producto</th><th>Movimiento</th><th>Cantidad</th></tr></thead><tbody>'+(rows or '<tr><td colspan="4">Sin movimientos.</td></tr>')+'</tbody></table></div></section>'
            self.respond(200,page('Movimientos de inventario',content,note,error,user,sess['csrf']))
        elif parsed.path == '/usuarios' and user['rol']=='administrador':
            rows=''.join(f'<tr><td>{escape(u["usuario"])}</td><td>{escape(u["rol"])}</td><td>{"Activo" if u["activo"] else "Inactivo"}</td><td><form method="post" action="/estado-usuario"><input type="hidden" name="user_id" value="{u["id"]}"><input type="hidden" name="activo" value="{0 if u["activo"] else 1}"><button class="btn secondary" type="submit">{"Desactivar" if u["activo"] else "Activar"}</button></form></td></tr>' for u in users(DEFAULT_DB))
            content='<section class="panel"><h2>Crear cuenta</h2><form class="form" action="/usuarios" method="post"><label>Usuario<input name="usuario" required minlength="3" maxlength="40"></label><label>Contraseña temporal (mínimo 10 caracteres)<input type="password" name="clave" minlength="10" required></label><label>Rol<select name="rol"><option value="operador">Operador</option><option value="administrador">Administrador</option></select></label><button type="submit" class="btn">Crear usuario</button></form></section><section class="panel"><h2>Cuentas</h2><div class="table-wrap"><table><thead><tr><th>Usuario</th><th>Rol</th><th>Estado</th><th>Acción</th></tr></thead><tbody>'+rows+'</tbody></table></div></section>'
            self.respond(200,page('Gestión de usuarios',content,note,error,user,sess['csrf']))
        elif parsed.path == '/cuenta':
            content='<section class="panel"><h2>Cambiar contraseña</h2><form method="post" action="/cuenta" class="form"><label>Contraseña actual<input type="password" name="actual" required></label><label>Nueva contraseña (mínimo 10 caracteres)<input type="password" name="nueva" minlength="10" required></label><button class="btn" type="submit">Actualizar contraseña</button></form></section><section class="panel"><h2>Cerrar sesión</h2><p>Finaliza tu sesión cuando termines de utilizar FerreGestión.</p><form method="post" action="/salir" class="logout-account"><button type="submit" class="btn secondary">Cerrar sesión</button></form></section>'
            self.respond(200,page('Mi cuenta',content,note,error,user,sess['csrf']))
        else:
            self.respond(404,page('No encontrado','<p>La página solicitada no existe.</p>',user=user,csrf=sess['csrf']))

    def do_POST(self):
        route=urlparse(self.path).path
        if route not in ('/ingresar','/salir','/venta-multiple','/usuarios','/estado-usuario','/cuenta','/productos','/ventas','/editar-producto','/ajustar-inventario','/pedidos','/entregar'):
            self.respond(404,page('No encontrado','<p>Ruta no encontrada.</p>'))
            return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<=0 or length>4096:
                raise ValidationError('La solicitud está vacía o es demasiado grande.')
            values=parse_qs(self.rfile.read(length).decode('utf-8'), keep_blank_values=True)
            val=lambda k: values.get(k,[''])[0]
            if route=='/ingresar':
                user=auth_user(DEFAULT_DB,val('usuario'),val('clave'))
                if user is None:
                    self.redirect('/ingresar','Usuario o contraseña incorrectos.',True)
                else:
                    token=create_session(user)
                    self.redirect('/','Sesión iniciada.',cookie=f'fg_session={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=28800')
                return
            user,sess=get_session(self,DEFAULT_DB)
            if not user or not sess:
                self.redirect('/ingresar','Debes iniciar sesión.',True)
                return
            if not hmac.compare_digest(val('csrf'),sess['csrf']):
                self.respond(403,page('Acceso denegado','<p>Token de formulario inválido. Recarga la página e inténtalo de nuevo.</p>',user=user,csrf=sess['csrf']))
                return
            if route=='/salir':
                clear_session(self)
                self.redirect('/ingresar',cookie='fg_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0')
                return
            if route in ('/usuarios','/estado-usuario') and user['rol']!='administrador':
                self.respond(403,page('Acceso denegado','<p>Solo administradores.</p>',user=user,csrf=sess['csrf']))
                return
            if route=='/usuarios':
                add_user(DEFAULT_DB,val('usuario'),val('clave'),val('rol'))
                self.redirect('/usuarios','Usuario creado correctamente.')
            elif route=='/estado-usuario':
                change_user_status(DEFAULT_DB,int(val('user_id')),bool(int(val('activo'))),user['id'])
                self.redirect('/usuarios','Estado de usuario actualizado.')
            elif route=='/cuenta':
                change_password(DEFAULT_DB,user['id'],val('actual'),val('nueva'))
                self.redirect('/cuenta','Contraseña actualizada.')
            elif route=='/venta-multiple':
                items=[]
                for n in range(1,5):
                    pid=val(f'producto_{n}')
                    qty=val(f'cantidad_{n}')
                    if pid:
                        items.append((int(pid),int(qty)))
                    elif qty:
                        raise ValidationError('Completa el producto para cada cantidad indicada.')
                sale_id=register_multi_sale(DEFAULT_DB,items)
                self.redirect('/ventas',f'Venta #{sale_id} registrada con varios artículos; inventario actualizado.')
            elif route=='/productos':
                amount=Decimal(val('precio'))
                if not amount.is_finite() or amount<0 or amount.as_tuple().exponent < -2:
                    raise ValidationError('El precio debe ser un número positivo con máximo dos decimales.')
                cents=int(amount*100)
                add_product(DEFAULT_DB,val('nombre'),val('categoria'),cents,int(val('existencias')))
                self.redirect('/productos','Producto guardado correctamente.')
            elif route=='/editar-producto':
                amount=Decimal(val('precio'))
                if not amount.is_finite() or amount<0 or amount.as_tuple().exponent < -2:
                    raise ValidationError('Precio inválido.')
                update_product(DEFAULT_DB,int(val('producto_id')),val('nombre'),val('categoria'),int(amount*100))
                self.redirect('/productos','Producto actualizado correctamente.')
            elif route=='/ajustar-inventario':
                adjust_stock(DEFAULT_DB,int(val('producto_id')),val('tipo'),int(val('cantidad')))
                self.redirect('/productos','Movimiento registrado correctamente.')
            elif route=='/pedidos':
                order_id=create_order(DEFAULT_DB,val('cliente'),int(val('producto_id')),int(val('cantidad')))
                self.redirect('/pedidos',f'Pedido #{order_id} guardado.')
            elif route=='/entregar':
                deliver_order(DEFAULT_DB,int(val('pedido_id')))
                self.redirect('/pedidos','Pedido marcado como entregado.')
            else:
                sale_id=register_sale(DEFAULT_DB,int(val('producto_id')),int(val('cantidad')))
                self.redirect('/ventas',f'Venta #{sale_id} registrada. El inventario se actualizó.')
        except (ValidationError,ValueError,InvalidOperation,OverflowError) as exc:
            message=str(exc) if isinstance(exc,ValidationError) else 'Revisa los valores ingresados.'
            self.redirect('/productos' if route in ('/editar-producto','/ajustar-inventario') else '/pedidos' if route=='/entregar' else '/ventas' if route=='/venta-multiple' else '/ingresar' if route=='/ingresar' else route,message,True)


if __name__=='__main__':
    setup_db()
    init_users(DEFAULT_DB)
    print(f'Prototipo disponible en http://{HOST}:{PORT}')
    print('Para detenerlo, presiona Ctrl+C.')
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()

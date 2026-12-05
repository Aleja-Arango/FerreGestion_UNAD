
# FerreGestión
# MAYRA ALEJANDRA ARANGO & JOHAN YESID ROA

Prototipo web funcional desarrollado como proyecto de grado de Ingeniería de Sistemas de la Universidad Nacional Abierta y a Distancia (UNAD).

## Descripción

FerreGestión es un sistema web orientado a apoyar la gestión de productos, inventarios, ventas, pedidos y entregas de pequeñas ferreterías.

El prototipo fue desarrollado tomando como referencia las necesidades identificadas en una ferretería de Acacías Meta, Colombia.

## Tecnologías utilizadas

- Python
- SQLite
- HTML y CSS
- Biblioteca estándar de Python (`http.server`)
- Visual Studio Code

## Requisitos

- Python 3 instalado.
- Navegador web actualizado.
- No requiere instalar bibliotecas externas mediante pip.

## Instalación y ejecución

1. Descargar el repositorio desde GitHub.
2. Descomprimir el proyecto y abrir su carpeta en Visual Studio Code.
3. Abrir una terminal en la carpeta principal.
4. Crear el usuario administrador ejecutando:

   ```bash
   python crear_admin.py
   ```

5. Ingresar un nombre de usuario y una contraseña de al menos 10 caracteres.
6. Iniciar el servidor:

   ```bash
   python app.py
   ```

7. Abrir el navegador en:

   http://127.0.0.1:8000

8. Iniciar sesión con las credenciales creadas.

La base de datos SQLite se genera automáticamente durante la configuración inicial.

## Funcionalidades principales

- Inicio de sesión y control de acceso por roles.
- Registro, consulta y actualización de productos.
- Control de existencias y movimientos de inventario.
- Registro de ventas individuales y múltiples.
- Validación de existencias antes de confirmar ventas.
- Consulta del historial de ventas.
- Registro de pedidos y actualización de entregas.
- Reportes básicos y alertas de inventario.
- Administración de usuarios.
- Cambio de contraseña.
- Generación y restauración de copias de seguridad.

## Roles de usuario

**Administrador:** puede acceder a las funcionalidades del sistema y administrar usuarios.

**Operador:** puede utilizar las funcionalidades comerciales, pero no tiene acceso a la administración de usuarios.

## Copias de seguridad

Para generar un respaldo de la base de datos, ejecutar:

```bash
python respaldar_db.py
```

El respaldo se almacena en la carpeta `respaldos/`.

La restauración se realiza mediante SQLite y debe efectuarse con el servidor detenido. Se recomienda restaurar primero en una base de datos independiente para verificar el respaldo.

## Pruebas

### Ejecución de pruebas automatizadas

El proyecto incluye pruebas automatizadas desarrolladas con la biblioteca estándar de Python.

Para ejecutar todas las pruebas, abrir una terminal en la carpeta principal del proyecto y utilizar el siguiente comando:

```bash
python -m unittest discover -v
```

Este comando permite ejecutar las pruebas disponibles y visualizar sus resultados en la terminal, identificando cuáles finalizaron correctamente y cuáles presentaron errores.

Ademas, el prototipo fue evaluado mediante doce pruebas que abarcaron funcionalidades comerciales, persistencia de datos, rendimiento, usabilidad, permisos y respaldo de información.

## Autores

- Mayra Alejandra Arango
- Jhoan Yesid Roa Díaz

Universidad Nacional Abierta y a Distancia (UNAD).

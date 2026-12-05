from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import secrets
import sqlite3

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
import jwt
from pydantic import BaseModel, Field
from typing import Literal

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('ROMEROS_DB_PATH', str(BASE_DIR / 'romeros.db')))
STATIC_DIR = BASE_DIR / 'static'
SECRET_PATH = BASE_DIR / '.romeros_jwt_secret'
ALGORITHM = 'HS256'
DURACION_TOKEN_HORAS = 8
ph = PasswordHasher()
esquema_bearer = HTTPBearer(auto_error=False)


def clave_jwt():
    """Conserva la clave en el equipo; no incluir el archivo en Git."""
    if os.environ.get('ROMEROS_JWT_SECRET'):
        return os.environ['ROMEROS_JWT_SECRET']
    try:
        fd = os.open(str(SECRET_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as archivo:
            archivo.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    return SECRET_PATH.read_text(encoding='utf-8').strip()


JWT_SECRET = clave_jwt()


def conectar():
    conexion = sqlite3.connect(DB_PATH, timeout=10)
    conexion.row_factory = sqlite3.Row
    conexion.execute('PRAGMA foreign_keys = ON')
    return conexion


def inicializar_db():
    with conectar() as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE,
                presentacion_kg REAL CHECK (presentacion_kg IS NULL OR presentacion_kg IN (24.5, 49, 50))
            );
            CREATE TABLE IF NOT EXISTS almacenes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL,
                almacen_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL CHECK (cantidad != 0),
                referencia TEXT,
                fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                tipo TEXT NOT NULL DEFAULT 'ingreso',
                usuario_id INTEGER,
                FOREIGN KEY (producto_id) REFERENCES productos(id),
                FOREIGN KEY (almacen_id) REFERENCES almacenes(id)
            );
            CREATE TABLE IF NOT EXISTS pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL,
                almacen_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                referencia TEXT,
                fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                usuario_id INTEGER,
                FOREIGN KEY (producto_id) REFERENCES productos(id),
                FOREIGN KEY (almacen_id) REFERENCES almacenes(id)
            );
            CREATE TABLE IF NOT EXISTS entregas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pedido_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pedido_id) REFERENCES pedidos(id)
            );
            CREATE TABLE IF NOT EXISTS inventario_ubicaciones (
                producto_id INTEGER NOT NULL,
                almacen_id INTEGER NOT NULL,
                PRIMARY KEY (producto_id, almacen_id),
                FOREIGN KEY (producto_id) REFERENCES productos(id),
                FOREIGN KEY (almacen_id) REFERENCES almacenes(id)
            );
            CREATE TABLE IF NOT EXISTS conteos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL,
                almacen_id INTEGER NOT NULL,
                fisico_teorico INTEGER NOT NULL,
                fisico_contado INTEGER NOT NULL CHECK (fisico_contado >= 0),
                diferencia INTEGER NOT NULL,
                observacion TEXT NOT NULL DEFAULT '',
                estado TEXT NOT NULL DEFAULT 'pendiente',
                fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                usuario_id INTEGER,
                resuelto_por INTEGER,
                resuelto_en TEXT,
                FOREIGN KEY (producto_id) REFERENCES productos(id),
                FOREIGN KEY (almacen_id) REFERENCES almacenes(id)
            );
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                rol TEXT NOT NULL CHECK (rol IN ('administrador', 'almacenero')),
                activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
                fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        # Migraciones no destructivas para las bases previas.
        for tabla, campo, tipo in [('movimientos','tipo',"TEXT NOT NULL DEFAULT 'ingreso'"),
                                   ('movimientos','usuario_id','INTEGER'),
                                   ('pedidos','usuario_id','INTEGER')]:
            existentes={r[1] for r in db.execute(f'PRAGMA table_info({tabla})')}
            if campo not in existentes:
                db.execute(f'ALTER TABLE {tabla} ADD COLUMN {campo} {tipo}')
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    inicializar_db()
    yield


app = FastAPI(title="ROMERO'S - API de Inventarios", version='0.2.0', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')


class Credenciales(BaseModel):
    usuario: str = Field(min_length=3, max_length=40)
    contrasena: str = Field(min_length=1)


class UsuarioNuevo(BaseModel):
    usuario: str = Field(min_length=3, max_length=40, pattern=r'^[a-zA-Z0-9._-]+$')
    contrasena: str = Field(min_length=10, max_length=128)
    rol: Literal['administrador', 'almacenero'] = 'almacenero'


def usuario_actual(credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer)):
    if credenciales is None or credenciales.scheme.lower() != 'bearer':
        raise HTTPException(status_code=401, detail='Inicia sesión para continuar', headers={'WWW-Authenticate': 'Bearer'})
    try:
        payload = jwt.decode(credenciales.credentials, JWT_SECRET, algorithms=[ALGORITHM])
        user_id = int(payload['sub'])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail='Sesión inválida o vencida', headers={'WWW-Authenticate': 'Bearer'})
    with conectar() as db:
        usuario = db.execute(
            'SELECT id, usuario, rol, activo FROM usuarios WHERE id = ?', (user_id,)
        ).fetchone()
    if not usuario or not usuario['activo']:
        raise HTTPException(status_code=401, detail='Usuario inactivo o inexistente')
    return dict(usuario)


def solo_admin(usuario: dict = Depends(usuario_actual)):
    if usuario['rol'] != 'administrador':
        raise HTTPException(status_code=403, detail='Solo los administradores pueden realizar esta operación')
    return usuario


@app.get('/')
def inicio():
    return RedirectResponse('/login')


@app.get('/login')
def mostrar_login():
    return FileResponse(STATIC_DIR / 'login.html')


@app.get('/panel')
def mostrar_panel():
    # La página no contiene datos privados: la API exige un token válido.
    return FileResponse(STATIC_DIR / 'index.html')


@app.post('/api/login')
def iniciar_sesion(datos: Credenciales):
    with conectar() as db:
        usuario = db.execute(
            'SELECT * FROM usuarios WHERE usuario = ?', (datos.usuario.strip().lower(),)
        ).fetchone()
    valido = False
    if usuario and usuario['activo']:
        try:
            valido = ph.verify(usuario['password_hash'], datos.contrasena)
        except (VerifyMismatchError, VerificationError):
            valido = False
    if not valido:
        raise HTTPException(status_code=401, detail='Usuario o contraseña incorrectos')

    vencimiento = datetime.now(timezone.utc) + timedelta(hours=DURACION_TOKEN_HORAS)
    token = jwt.encode({'sub': str(usuario['id']), 'exp': vencimiento}, JWT_SECRET, algorithm=ALGORITHM)
    return {
        'access_token': token,
        'token_type': 'bearer',
        'usuario': {'id': usuario['id'], 'usuario': usuario['usuario'], 'rol': usuario['rol']}
    }


@app.get('/api/yo')
def mi_perfil(usuario: dict = Depends(usuario_actual)):
    return {'id': usuario['id'], 'usuario': usuario['usuario'], 'rol': usuario['rol']}


@app.get('/api/usuarios')
def listar_usuarios(admin: dict = Depends(solo_admin)):
    with conectar() as db:
        filas = db.execute('SELECT id, usuario, rol, activo, fecha FROM usuarios ORDER BY usuario').fetchall()
        return [dict(fila) for fila in filas]


@app.post('/api/usuarios', status_code=201)
def crear_usuario(datos: UsuarioNuevo, admin: dict = Depends(solo_admin)):
    with conectar() as db:
        try:
            cursor = db.execute(
                'INSERT INTO usuarios (usuario, password_hash, rol) VALUES (?, ?, ?)',
                (datos.usuario.strip().lower(), ph.hash(datos.contrasena), datos.rol)
            )
            db.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail='Nombre de usuario ya registrado')
    return {'id': cursor.lastrowid, 'usuario': datos.usuario.strip().lower(), 'rol': datos.rol}


class ProductoNuevo(BaseModel):
    nombre: str = Field(min_length=2)
    presentacion_kg: float | None = None


class AlmacenNuevo(BaseModel):
    nombre: str = Field(min_length=2)


class MovimientoNuevo(BaseModel):
    producto_id: int = Field(gt=0)
    almacen_id: int = Field(gt=0)
    cantidad: int = Field(gt=0)
    referencia: str = Field(default='', max_length=100)


class PedidoNuevo(BaseModel):
    producto_id: int = Field(gt=0)
    almacen_id: int = Field(gt=0)
    cantidad: int = Field(gt=0)
    referencia: str = Field(default='', max_length=100)


class EntregaNueva(BaseModel):
    cantidad: int = Field(gt=0)


@app.get('/api/productos')
def listar_productos(usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        return [dict(f) for f in db.execute('SELECT * FROM productos ORDER BY nombre').fetchall()]


@app.post('/api/productos', status_code=201)
def crear_producto(producto: ProductoNuevo, admin: dict = Depends(solo_admin)):
    if producto.presentacion_kg is not None and producto.presentacion_kg not in (24.5, 49, 50):
        raise HTTPException(400, 'Presentación no permitida')
    with conectar() as db:
        try:
            cursor = db.execute(
                'INSERT INTO productos (nombre, presentacion_kg) VALUES (?, ?)',
                (producto.nombre.strip(), producto.presentacion_kg)
            )
            db.commit()
            return {'id': cursor.lastrowid, 'nombre': producto.nombre.strip(), 'presentacion_kg': producto.presentacion_kg}
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Producto duplicado')


@app.get('/api/almacenes')
def listar_almacenes(usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        return [dict(f) for f in db.execute('SELECT id, nombre FROM almacenes ORDER BY nombre').fetchall()]


@app.post('/api/almacenes', status_code=201)
def crear_almacen(almacen: AlmacenNuevo, admin: dict = Depends(solo_admin)):
    with conectar() as db:
        try:
            cursor = db.execute('INSERT INTO almacenes (nombre) VALUES (?)', (almacen.nombre.strip(),))
            db.commit()
            return {'id': cursor.lastrowid, 'nombre': almacen.nombre.strip()}
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Almacén duplicado')


@app.get('/api/inventario')
def consultar_inventario(usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        registros = db.execute("""
            WITH posiciones AS (
                SELECT producto_id, almacen_id FROM inventario_ubicaciones
                UNION SELECT producto_id, almacen_id FROM movimientos
                UNION SELECT producto_id, almacen_id FROM pedidos
            ), fis AS (
                SELECT producto_id, almacen_id, SUM(cantidad) stock_fisico
                FROM movimientos GROUP BY producto_id, almacen_id
            ), res AS (
                SELECT pe.producto_id, pe.almacen_id,
                       SUM(pe.cantidad - COALESCE(en.total,0)) reservado
                FROM pedidos pe LEFT JOIN (
                    SELECT pedido_id, SUM(cantidad) total FROM entregas GROUP BY pedido_id
                ) en ON en.pedido_id=pe.id GROUP BY pe.producto_id,pe.almacen_id
            )
            SELECT a.id AS almacen_id, a.nombre AS almacen, p.id AS producto_id,
                   p.nombre AS producto, p.presentacion_kg,
                   COALESCE(fis.stock_fisico,0) sacos_fisicos,
                   COALESCE(res.reservado,0) sacos_reservados,
                   COALESCE(fis.stock_fisico,0)-COALESCE(res.reservado,0) sacos_disponibles
            FROM posiciones pos JOIN productos p ON p.id=pos.producto_id
              JOIN almacenes a ON a.id=pos.almacen_id
            LEFT JOIN fis ON fis.producto_id=pos.producto_id AND fis.almacen_id=pos.almacen_id
            LEFT JOIN res ON res.producto_id=pos.producto_id AND res.almacen_id=pos.almacen_id
            ORDER BY a.nombre,p.nombre
        """).fetchall()
    return [dict(f) for f in registros]


@app.post('/api/ingresos', status_code=201)
def registrar_ingreso(datos: MovimientoNuevo, usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        producto = db.execute('SELECT id FROM productos WHERE id = ?', (datos.producto_id,)).fetchone()
        almacen = db.execute('SELECT id FROM almacenes WHERE id = ?', (datos.almacen_id,)).fetchone()
        if not producto:
            raise HTTPException(404, 'Producto no encontrado')
        if not almacen:
            raise HTTPException(404, 'Almacén no encontrado')
        db.execute('INSERT OR IGNORE INTO inventario_ubicaciones (producto_id, almacen_id) VALUES (?, ?)', (datos.producto_id, datos.almacen_id))
        cursor = db.execute('''
            INSERT INTO movimientos (producto_id, almacen_id, cantidad, referencia, tipo, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (datos.producto_id, datos.almacen_id, datos.cantidad, datos.referencia, 'ingreso', usuario['id']))
        db.commit()
        return {'id': cursor.lastrowid, 'mensaje': 'Ingreso registrado correctamente', 'cantidad': datos.cantidad}


def stock_actual(db, producto_id, almacen_id):
    fisico = db.execute('''
        SELECT COALESCE(SUM(cantidad), 0) FROM movimientos
        WHERE producto_id = ? AND almacen_id = ?
    ''', (producto_id, almacen_id)).fetchone()[0]
    reservado = db.execute('''
        SELECT COALESCE(SUM(p.cantidad), 0) - COALESCE((
            SELECT SUM(e.cantidad)
            FROM entregas e JOIN pedidos p2 ON p2.id = e.pedido_id
            WHERE p2.producto_id = ? AND p2.almacen_id = ?
        ), 0)
        FROM pedidos p WHERE p.producto_id = ? AND p.almacen_id = ?
    ''', (producto_id, almacen_id, producto_id, almacen_id)).fetchone()[0]
    return fisico, reservado, fisico - reservado


@app.post('/api/salidas', status_code=201, responses={409: {'description': 'Stock disponible insuficiente'}})
def registrar_salida(datos: MovimientoNuevo, usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM productos WHERE id = ?', (datos.producto_id,)).fetchone():
            raise HTTPException(404, 'Producto no encontrado')
        if not db.execute('SELECT 1 FROM almacenes WHERE id = ?', (datos.almacen_id,)).fetchone():
            raise HTTPException(404, 'Almacén no encontrado')
        fisico, reservado, disponible = stock_actual(db, datos.producto_id, datos.almacen_id)
        if datos.cantidad > disponible:
            raise HTTPException(
                409,
                f'Stock disponible insuficiente. Físico: {fisico}, Reservado: {reservado}, Disponible: {disponible} sacos'
            )
        db.execute('INSERT OR IGNORE INTO inventario_ubicaciones (producto_id, almacen_id) VALUES (?, ?)', (datos.producto_id, datos.almacen_id))
        cursor = db.execute('''
            INSERT INTO movimientos (producto_id, almacen_id, cantidad, referencia, tipo, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (datos.producto_id, datos.almacen_id, -datos.cantidad, datos.referencia, 'salida', usuario['id']))
        db.commit()
        return {
            'id': cursor.lastrowid,
            'mensaje': 'Salida registrada correctamente',
            'cantidad': datos.cantidad,
            'stock_restante': fisico - datos.cantidad,
            'reservado': reservado,
            'disponible_restante': disponible - datos.cantidad
        }



# APF3_RESERVAS_UI_V1 — Consulta de pedidos y sus entregas.
@app.get('/api/pedidos')
def listar_pedidos(usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        filas = db.execute("""
            SELECT pe.id AS pedido_id, pe.referencia, pe.fecha,
                   p.nombre AS producto, a.nombre AS almacen,
                   pe.cantidad AS reservado_inicial,
                   COALESCE(en.entregado, 0) AS entregado,
                   pe.cantidad - COALESCE(en.entregado, 0) AS pendiente
            FROM pedidos pe
            JOIN productos p ON p.id = pe.producto_id
            JOIN almacenes a ON a.id = pe.almacen_id
            LEFT JOIN (
                SELECT pedido_id, SUM(cantidad) AS entregado
                FROM entregas GROUP BY pedido_id
            ) en ON en.pedido_id = pe.id
            ORDER BY pe.id DESC
        """).fetchall()
        return [dict(f) for f in filas]

@app.post('/api/pedidos', status_code=201)
def crear_pedido(datos: PedidoNuevo, usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM productos WHERE id = ?', (datos.producto_id,)).fetchone():
            raise HTTPException(404, 'Producto no encontrado')
        if not db.execute('SELECT 1 FROM almacenes WHERE id = ?', (datos.almacen_id,)).fetchone():
            raise HTTPException(404, 'Almacén no encontrado')
        fisico, reservado, disponible = stock_actual(db, datos.producto_id, datos.almacen_id)
        if datos.cantidad > disponible:
            raise HTTPException(409, f'Stock disponible insuficiente: {disponible} sacos')
        db.execute('INSERT OR IGNORE INTO inventario_ubicaciones (producto_id, almacen_id) VALUES (?, ?)', (datos.producto_id, datos.almacen_id))
        cursor = db.execute('''
            INSERT INTO pedidos (producto_id, almacen_id, cantidad, referencia, usuario_id)
            VALUES (?, ?, ?, ?, ?)
        ''', (datos.producto_id, datos.almacen_id, datos.cantidad, datos.referencia, usuario['id']))
        db.commit()
        return {'pedido_id': cursor.lastrowid, 'reservado': datos.cantidad, 'disponible_restante': disponible - datos.cantidad}


@app.post('/api/pedidos/{pedido_id}/entregas', status_code=201)
def registrar_entrega(pedido_id: int, datos: EntregaNueva, usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        db.execute('BEGIN IMMEDIATE')
        pedido = db.execute('SELECT * FROM pedidos WHERE id = ?', (pedido_id,)).fetchone()
        if not pedido:
            raise HTTPException(404, 'Pedido no encontrado')
        entregado = db.execute('SELECT COALESCE(SUM(cantidad), 0) FROM entregas WHERE pedido_id = ?', (pedido_id,)).fetchone()[0]
        pendiente = pedido['cantidad'] - entregado
        if datos.cantidad > pendiente:
            raise HTTPException(409, f'Solo quedan {pendiente} sacos pendientes')
        fisico, _, _ = stock_actual(db, pedido['producto_id'], pedido['almacen_id'])
        if datos.cantidad > fisico:
            raise HTTPException(409, 'Stock físico insuficiente')
        db.execute('INSERT INTO entregas (pedido_id, cantidad) VALUES (?, ?)', (pedido_id, datos.cantidad))
        db.execute('''
            INSERT INTO movimientos (producto_id, almacen_id, cantidad, referencia, tipo, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (pedido['producto_id'], pedido['almacen_id'], -datos.cantidad, f'Entrega del pedido {pedido_id}', 'entrega', usuario['id']))
        db.commit()
        return {
            'pedido_id': pedido_id, 'entregado_ahora': datos.cantidad,
            'pendiente': pendiente - datos.cantidad, 'stock_fisico_restante': fisico - datos.cantidad
        }


# Endpoints de monitoreo.
@app.get('/health/live')
def health_live():
    return {'status': 'ok', 'service': 'romeros-inventario'}


@app.get('/health/ready')
def health_ready():
    try:
        with conectar() as db:
            db.execute('SELECT 1').fetchone()
            db.execute('SELECT COUNT(*) FROM productos').fetchone()
        return {'status': 'ready', 'database': 'ok'}
    except sqlite3.Error:
        raise HTTPException(503, 'Base de datos no disponible')


@app.get('/api/historial')
def listar_historial(limite: int = 150, usuario: dict = Depends(usuario_actual)):
    limite=max(1,min(limite,500))
    with conectar() as db:
        filas=db.execute('''
            SELECT m.id, m.fecha, m.tipo, m.cantidad, m.referencia,
                   p.nombre producto, a.nombre almacen,
                   COALESCE(u.usuario,'Sistema') responsable
            FROM movimientos m JOIN productos p ON p.id=m.producto_id
            JOIN almacenes a ON a.id=m.almacen_id
            LEFT JOIN usuarios u ON u.id=m.usuario_id
            ORDER BY m.id DESC LIMIT ?
        ''',(limite,)).fetchall()
    return [dict(x) for x in filas]


class ConteoNuevo(BaseModel):
    producto_id: int = Field(gt=0)
    almacen_id: int = Field(gt=0)
    fisico_contado: int = Field(ge=0)
    observacion: str = Field(default='', max_length=240)


class ResolucionConteo(BaseModel):
    accion: Literal['ajustar','descartar']


@app.get('/api/conteos')
def listar_conteos(usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        filas=db.execute('''
            SELECT c.*,p.nombre producto,a.nombre almacen,
                   COALESCE(u.usuario,'Sistema') registrado_por
            FROM conteos c JOIN productos p ON p.id=c.producto_id
            JOIN almacenes a ON a.id=c.almacen_id
            LEFT JOIN usuarios u ON u.id=c.usuario_id
            ORDER BY c.id DESC LIMIT 250
        ''').fetchall()
    return [dict(f) for f in filas]


@app.post('/api/conteos', status_code=201)
def crear_conteo(datos: ConteoNuevo, usuario: dict = Depends(usuario_actual)):
    with conectar() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM productos WHERE id=?',(datos.producto_id,)).fetchone():
            raise HTTPException(404,'Producto no encontrado')
        if not db.execute('SELECT 1 FROM almacenes WHERE id=?',(datos.almacen_id,)).fetchone():
            raise HTTPException(404,'Almacén no encontrado')
        fisico, reservado, disponible = stock_actual(db,datos.producto_id,datos.almacen_id)
        diferencia=datos.fisico_contado-fisico
        estado='sin_diferencia' if diferencia==0 else 'pendiente'
        cursor=db.execute('''
            INSERT INTO conteos (producto_id,almacen_id,fisico_teorico,fisico_contado,diferencia,observacion,estado,usuario_id)
            VALUES (?,?,?,?,?,?,?,?)
        ''',(datos.producto_id,datos.almacen_id,fisico,datos.fisico_contado,diferencia,datos.observacion.strip(),estado,usuario['id']))
        db.commit()
        return {'id':cursor.lastrowid,'teorico':fisico,'contado':datos.fisico_contado,'diferencia':diferencia,'estado':estado}


@app.post('/api/conteos/{conteo_id}/resolver')
def resolver_conteo(conteo_id: int, datos: ResolucionConteo, admin: dict = Depends(solo_admin)):
    with conectar() as db:
        db.execute('BEGIN IMMEDIATE')
        c=db.execute('SELECT * FROM conteos WHERE id=?',(conteo_id,)).fetchone()
        if not c: raise HTTPException(404,'Conteo no encontrado')
        if c['estado']!='pendiente': raise HTTPException(409,'Conteo ya resuelto')
        if datos.accion=='ajustar':
            fisico,reservado,_=stock_actual(db,c['producto_id'],c['almacen_id'])
            if fisico!=c['fisico_teorico']:
                raise HTTPException(409,'El inventario cambió después del conteo; registre un conteo nuevo')
            if c['fisico_contado']<reservado:
                raise HTTPException(409,'El conteo no puede dejar menos stock físico que el reservado')
            db.execute('''
                INSERT INTO movimientos (producto_id,almacen_id,cantidad,referencia,tipo,usuario_id)
                VALUES (?,?,?,?,?,?)
            ''',(c['producto_id'],c['almacen_id'],c['diferencia'],f'Ajuste aprobado de conteo #{conteo_id}','ajuste',admin['id']))
            estado='ajustado'
        else:
            estado='descartado'
        db.execute('''UPDATE conteos SET estado=?,resuelto_por=?,resuelto_en=CURRENT_TIMESTAMP WHERE id=?''',(estado,admin['id'],conteo_id))
        db.commit()
    return {'conteo_id':conteo_id,'estado':estado}

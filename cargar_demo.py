"""Prepara una base de demostración nueva sin modificar otra existente."""
from pathlib import Path
import sqlite3
from main import inicializar_db, DB_PATH

# Existencias de corte proporcionadas por la empresa. No se suministró fecha del corte.
ALMACENES = {
 'Almacén A': [
  ('AMAZONAS',0), ('CLASIFICADO',643), ('GALLITO',1004),
  ('GALLITO 24.5KG',20), ('CHOCHERITA',10), ('FOOD',85),
  ('MOLINO VIEJO',41), ('GRANITO EXTRA',1009), ('MOROCHO',0),
  ('ARROCILLO S/L',18), ('TUCANO',5), ('AMARILLO DESCARTE',23)
 ],
 'Almacén 1B': [
  ('GALLITO',3165),('FUCSIA CHINO',199),('VERDE CHINO',0),('JAIRITO',215),
  ('FUCSIA DESCARTE',290),('NARANJA DESCARTE',635),('EMOCIONES + FOOD',168),
  ('FOOD',1900),('ARROCILLO S/R',0),('CHOCHERITA',0),('CASS MOROCHO',280),
  ('DESCARTE S/L',58),('MOROCHO',507),('MOLINO VIEJO',392),('TUCANO',9),
  ('CASS FUCSIA',755),('GENERAL VERDE AÑEJO',212)
 ],
 'Almacén 2B': [
  ('FUCSIA DESCARTE',171),('CASS FUCSIA',2368),('SACO BLANCO',0),
  ('CASS AMARILLO',885),('CHOLA ARROZ',109),('TUCANO',1106)
 ]
}
# Sólo estos pedidos son ficticios, para demostrar el módulo de reservas.
RESERVAS_DEMO = [
 ('Almacén 1B','GALLITO',120,'DEMO-RES-001'),
 ('Almacén 1B','FOOD',85,'DEMO-RES-002'),
 ('Almacén A','GRANITO EXTRA',45,'DEMO-RES-003'),
 ('Almacén 2B','CASS FUCSIA',130,'DEMO-RES-004'),
 ('Almacén 2B','TUCANO',80,'DEMO-RES-005')
]


def cargar():
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as con:
            try:
                if con.execute('SELECT COUNT(*) FROM movimientos').fetchone()[0] or con.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0]:
                    raise SystemExit(f'La BD {DB_PATH} ya tiene datos: no se modificó. Utiliza otra carpeta para preparar una demo nueva.')
            except sqlite3.OperationalError:
                pass
    inicializar_db()
    with sqlite3.connect(DB_PATH) as db:
        db.execute('PRAGMA foreign_keys=ON')
        if db.execute('SELECT COUNT(*) FROM productos').fetchone()[0]:
            raise SystemExit('Ya existen productos; no se añadieron registros para evitar duplicados.')
        almacenes={}
        productos={}
        for nombre in ALMACENES:
            almacenes[nombre]=db.execute('INSERT INTO almacenes(nombre) VALUES (?)',(nombre,)).lastrowid
        for entradas in ALMACENES.values():
            for nombre,_ in entradas:
                if nombre not in productos:
                    kg=24.5 if nombre=='GALLITO 24.5KG' else None
                    productos[nombre]=db.execute('INSERT INTO productos(nombre,presentacion_kg) VALUES (?,?)',(nombre,kg)).lastrowid
        for nombre_alm, entradas in ALMACENES.items():
            for nombre_producto,cantidad in entradas:
                pid=productos[nombre_producto];aid=almacenes[nombre_alm]
                db.execute('INSERT INTO inventario_ubicaciones(producto_id,almacen_id) VALUES (?,?)',(pid,aid))
                if cantidad>0:
                    db.execute('''INSERT INTO movimientos (producto_id,almacen_id,cantidad,referencia,tipo)
                                  VALUES (?, ?, ?, 'CORTE-INICIAL', 'inicial')''',(pid,aid,cantidad))
        for almacen,producto,cantidad,referencia in RESERVAS_DEMO:
            db.execute('''INSERT INTO pedidos (producto_id,almacen_id,cantidad,referencia)
                          VALUES (?,?,?,?)''',(productos[producto],almacenes[almacen],cantidad,referencia))
        db.commit()
        fisico=db.execute('SELECT SUM(cantidad) FROM movimientos').fetchone()[0]
        reservado=db.execute('SELECT SUM(cantidad) FROM pedidos').fetchone()[0]
        assert fisico==16282,(fisico,'Total físico incorrecto')
        assert reservado==460
        for a,total in [('Almacén A',2858),('Almacén 1B',8785),('Almacén 2B',4639)]:
            n=db.execute('''SELECT COALESCE(SUM(m.cantidad),0) FROM movimientos m
                JOIN almacenes a ON a.id=m.almacen_id WHERE a.nombre=?''',(a,)).fetchone()[0]
            assert n==total,(a,n,total)
        print(f'Base lista: {fisico:,} sacos físicos, {reservado} reservados ficticios, {fisico-reservado:,} disponibles.');print('Crea tu propio usuario con: python crear_admin.py')

if __name__=='__main__':
    cargar()

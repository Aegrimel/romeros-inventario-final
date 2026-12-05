"""Copia SQLite consistente: ejecución manual o programada desde Windows."""
from pathlib import Path
from datetime import datetime
import sqlite3
from main import DB_PATH, BASE_DIR


def main():
    if not DB_PATH.is_file():
        raise SystemExit('No se encontró la base de datos. Primero prepara el sistema.')
    destino=BASE_DIR/'backups'
    destino.mkdir(exist_ok=True)
    archivo=destino/f'romeros_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
    with sqlite3.connect(DB_PATH) as original, sqlite3.connect(archivo) as copia:
        original.backup(copia)
        resultado=copia.execute('PRAGMA integrity_check').fetchone()[0]
        if resultado != 'ok':
            archivo.unlink(missing_ok=True)
            raise SystemExit(f'No se pudo verificar el respaldo: {resultado}')
    print(f'Respaldo verificado: {archivo} ({archivo.stat().st_size} bytes)')


if __name__=='__main__':
    main()

import getpass
import re
import sqlite3

from main import conectar, inicializar_db, ph


def main():
    inicializar_db()
    nombre = input('Nombre del administrador (3-40 caracteres, sin espacios): ').strip().lower()
    if not re.fullmatch(r'[a-zA-Z0-9._-]{3,40}', nombre):
        print('Nombre inválido. Usa letras, números, punto, guion o guion bajo.')
        return
    contrasena = getpass.getpass('Contraseña (mínimo 10 caracteres): ')
    repetir = getpass.getpass('Repite la contraseña: ')
    if len(contrasena) < 10 or contrasena != repetir:
        print('Las contraseñas no coinciden o tienen menos de 10 caracteres.')
        return
    with conectar() as db:
        try:
            db.execute(
                'INSERT INTO usuarios (usuario, password_hash, rol) VALUES (?, ?, ?)',
                (nombre, ph.hash(contrasena), 'administrador')
            )
            db.commit()
        except sqlite3.IntegrityError:
            print('Ese usuario ya existe. Elige otro nombre.')
            return
    print('Administrador creado correctamente.')


if __name__ == '__main__':
    main()

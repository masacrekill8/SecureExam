"""Genera credenciales del piloto a partir de una clave privada del entorno."""

import argparse
from base64 import urlsafe_b64encode
from getpass import getpass
from hmac import digest
from pathlib import Path


def pilot_accounts():
    yield 'administrador@secureexam.test', 'administrador'
    for group in range(1, 4):
        yield f'profesor{group:02}@secureexam.test', 'profesor'
    for student in range(1, 16):
        yield f'estudiante{student:02}@secureexam.test', 'estudiante'


def pilot_password(secret, email):
    if len(secret) < 32:
        raise ValueError('La clave privada del piloto debe tener al menos 32 caracteres.')
    return urlsafe_b64encode(digest(secret.encode(), f'secureexam-pilot-v1:{email}'.encode(), 'sha256')).decode().rstrip('=')


if __name__ == '__main__':
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archivo', type=Path, help='Archivo privado nuevo en el que guardar las credenciales')
    args = parser.parse_args()
    secret = getpass('Clave privada del piloto de este entorno: ')
    rows = [f'{role}\t{email}\t{pilot_password(secret, email)}\n' for email, role in pilot_accounts()]
    fd = os.open(args.archivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as output:
        output.writelines(rows)
    print('Credenciales guardadas en el archivo privado.')

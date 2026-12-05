"""Initialize the deployment database and start the WSGI server."""

import os
import subprocess
import sys


def main():
    for command in (('migrate', '--noinput'), ('bootstrap_admin',)):
        subprocess.run([sys.executable, 'manage.py', *command], check=True)

    os.execvp('gunicorn', [
        'gunicorn', 'config.wsgi:application', '--bind', '0.0.0.0:8000',
        '--workers', '2',
    ])


if __name__ == '__main__':
    main()

"""Crea respaldo consistente en respaldos/ con SQLite Backup API."""
from datetime import datetime
from pathlib import Path
import sqlite3
from database import DEFAULT_DB

if __name__ == '__main__':
    if not DEFAULT_DB.exists():
        raise SystemExit('No existe ferreteria.db todavía.')
    folder=Path(__file__).resolve().parent/'respaldos'
    folder.mkdir(exist_ok=True)
    target=folder/f'ferreteria_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
    with sqlite3.connect(DEFAULT_DB) as source, sqlite3.connect(target) as dest:
        source.backup(dest)
    print(f'Respaldo creado: {target}')

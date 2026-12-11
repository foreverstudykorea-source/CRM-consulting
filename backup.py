import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from backend.config import DATABASE_PATH, DATA_DIR


def main():
    backup_dir = Path(DATA_DIR) / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"forever-crm-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.db"
    source = sqlite3.connect(DATABASE_PATH)
    destination = sqlite3.connect(target)
    with destination:
        source.backup(destination)
    source.close()
    destination.close()
    backups = sorted(backup_dir.glob("forever-crm-*.db"), reverse=True)
    for old_backup in backups[14:]:
        old_backup.unlink()
    print(f"Backup yaratildi: {target}")


if __name__ == "__main__":
    main()

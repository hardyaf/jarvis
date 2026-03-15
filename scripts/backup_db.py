from pathlib import Path
from shutil import copy2
from datetime import datetime

src = Path("data/app.db")
dst_dir = Path("data/backups")
dst_dir.mkdir(parents=True, exist_ok=True)

if src.exists():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    copy2(src, dst_dir / f"app_{timestamp}.db")
    print("Backup created.")
else:
    print("No database file found.")

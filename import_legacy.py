"""import_legacy.py: copy the older SCHEDULED lines of marketing-submissions.tsv into schedule.jsonl, with previews where
the line names a ~/Downloads folder and a short number. Posts cleared from the page are left out. Run by hand; safe to repeat."""
import glob
import json
import os
import re
import subprocess as sp
import sys
import tempfile
from pathlib import Path

import server

HOME = Path.home()
have = {(i.get("product"), i["platform"], i["date"]) for i in server.structured()}
gone = server.hidden()
rows = []
for item in server.legacy():
    if (item["product"], item["platform"], item["date"]) in have:
        continue
    if server.post_id(item) in gone:
        continue
    folder = re.search(r"~/Downloads/([^/\s;]+)/?", item["notes"])
    number = re.search(r"(?:short|batch #)\s*#?(\d{2})\b", item["title"] + " " + item["notes"], re.I)
    if folder:
        root = HOME / "Downloads" / folder.group(1)
        if number:
            videos, covers = sorted(glob.glob(str(root / f"{number.group(1)}-*.mp4"))), sorted(glob.glob(str(root / "covers" / f"{number.group(1)}-*.jpg")))
        else:
            videos = [v for v in sorted(glob.glob(str(root / "*.mp4"))) if not re.match(r"\d{2}-", os.path.basename(v))]
            videos, covers = (videos if len(videos) == 1 else []), []
        if videos:
            item["video"] = videos[0]
        if covers:
            item["cover"] = covers[0]
    item.pop("past", None)
    rows.append(item)
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
    f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
print(sp.check_output([sys.executable, "add.py", "--file", f.name], text=True).strip() if rows else "nothing new")

"""Download pinned inputs, verify SHA-256, and regenerate the paper exhibits."""
import csv
import hashlib
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected SHA-256 for {path.name}")

def download(url, path, digest):
    if path.exists():
        verify(path, digest)
        return
    if "--offline" in sys.argv[1:]:
        raise FileNotFoundError(path)
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".part")
    for retry in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent":"TrancoResearchReplication/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response, tmp.open("wb") as data:
                while chunk := response.read(1024*256):
                    data.write(chunk)
            break
        except (OSError, urllib.error.URLError):
            if retry == 2:
                subprocess.run(["curl", "--fail", "--location", "--retry", "2",
                                "--max-time", "120", "--output", str(tmp), url], check=True)
            else:
                time.sleep(2**retry)
    verify(tmp, digest)
    tmp.replace(path)

def main():
    with (ROOT/"sources.csv").open(encoding="utf-8", newline="") as file:
        lists = list(csv.DictReader(file))
    for entry in lists:
        download(entry["download"], ROOT/"tranco200"/f"{entry['date']}.csv", entry["sha256"])
    inputs = json.loads((ROOT/"forensic_sources.json").read_text(encoding="utf-8"))
    for entry in inputs:
        download(entry["url"], ROOT/"forensics"/entry["file"], entry["sha256"])
    for script in ("analyze.py","extensions.py","plots.py"):
        subprocess.run([sys.executable, str(ROOT/script)],check=True)

if __name__ == "__main__":
    main()

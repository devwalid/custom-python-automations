import hashlib, requests
from bs4 import BeautifulSoup
from pathlib import Path
from cpa.core.logger import get_logger

log = get_logger("cpa.monitor")

def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()

def check_once(url: str, selector: str, last_hash_path: str) -> bool:
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    content = r.content
    if selector:
        soup = BeautifulSoup(content, "html.parser")
        sel = soup.select_one(selector)
        content = (sel.get_text(strip=True) if sel else soup.get_text()).encode()
    
    new_hash = _digest(content)
    f = Path(last_hash_path)
    old = f.read_text().strip() if f.exists() else ""
    changed = (new_hash != old)
    f.write_text(new_hash)
    log.info("Changed" if changed else "No change")
    return changed
import re

def normalize_mac(mac: str) -> str:
    mac = (mac or "").strip()
    if not mac: return ""
    mac = mac.lower().replace("-", ":")
    mac = re.sub(r"[^0-9a-f:]", "", mac)
    parts = [p.zfill(2) for p in mac.split(":") if p]
    parts += ["00"] * max(0, 6-len(parts))
    return ":".join(parts[:6])

def inc_mac(mac: str, n: int) -> str:
    if not mac: return ""
    base = int(mac.replace(":", ""), 16)
    v = (base + n) & ((1<<48)-1)
    s = f"{v:012x}"
    return ":".join(s[i:i+2] for i in range(0,12,2))

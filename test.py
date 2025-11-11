import re
import ipaddress

def sanitize_label(lbl: str) -> str:
    s = (lbl or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")

def prefix_len(cidr: str, default: int = 24) -> int:
    try:
        return ipaddress.ip_network(cidr, strict=False).prefixlen
    except Exception:
        return default

def first_non_overlapping_cidr(template_cidr: str, existing: list[str], start_offset: int = 1) -> str:
    """Use same prefixlen as template; bump network number until non-overlap."""
    try:
        base = ipaddress.ip_network(template_cidr, strict=False)
    except Exception:
        base = ipaddress.ip_network("10.100.0.0/24", strict=False)
    step = 1 << (32 - base.prefixlen)
    used = [ipaddress.ip_network(c, strict=False) for c in existing if c]
    i = max(0, int(start_offset))
    while True:
        new_net_int = int(base.network_address) + i * step
        new_net = ipaddress.ip_network((new_net_int, base.prefixlen))
        if all(not new_net.overlaps(u) for u in used):
            return str(new_net)
        i += 1

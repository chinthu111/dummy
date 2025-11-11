# app/utils/ip.py
import ipaddress
import re

def sanitize_label(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "asset"

def prefix_len(cidr: str, default: int = 24) -> int:
    try:
        return ipaddress.ip_network(cidr, strict=False).prefixlen
    except Exception:
        return default

def suffix_from_template(tpl: str, asset_label: str, replica: int, asset_index: int) -> str:
    return tpl.format(asset_label=sanitize_label(asset_label), replica=replica, asset_index=asset_index)

def safe_replica_offset(base_ids: list[int]) -> int:
    if not base_ids:
        return 1
    return max(1, max(base_ids) - min(base_ids) + 1)

def first_non_overlapping_cidr(template_cidr: str, existing_cidrs: list[str], start_offset: int = 0) -> str:
    """
    Find the first CIDR of same size as template_cidr that doesn't overlap existing_cidrs.
    We bump the network address by +N * size each iteration.
    """
    base = ipaddress.ip_network(template_cidr, strict=False)
    size = base.num_addresses
    used = [ipaddress.ip_network(c, strict=False) for c in existing_cidrs if c]
    n = 0 + start_offset
    while True:
        cand_int = int(base.network_address) + n * size
        cand_net = ipaddress.ip_network((cand_int, base.prefixlen))
        if all(not cand_net.overlaps(u) for u in used):
            return str(cand_net.with_prefixlen)
        n += 1

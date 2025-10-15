import re, ipaddress

def network_available_hosts(cidr: str, reserve_first: int = 0, reserve_last: int = 0):
    if not cidr: return []
    try:
        net = ipaddress.ip_network(cidr, strict=False)
        hosts = list(net.hosts()) if net.prefixlen <= 30 else [ipaddress.ip_address(ip) for ip in net]
        first_cut = max(0, int(reserve_first or 0))
        last_cut  = max(0, int(reserve_last or 0))
        usable = hosts[first_cut: len(hosts)-last_cut if last_cut else None]
        return [str(h) for h in usable]
    except Exception:
        return []

def cidr_offset(base_cidr: str, offset: int) -> str:
    net = ipaddress.ip_network(base_cidr, strict=False)
    if net.version != 4:
        raise ValueError("Only IPv4 CIDRs supported")
    block_size = 1 << (32 - net.prefixlen)
    start = int(net.network_address) + offset * block_size
    max_start = (1<<32) - block_size
    if start > max_start:
        raise ValueError("CIDR overflow")
    return f"{ipaddress.IPv4Address(start)}/{net.prefixlen}"

def prefix_len(cidr: str, fallback=24) -> int:
    try:
        return ipaddress.ip_network(cidr, strict=False).prefixlen
    except Exception:
        return fallback

def sanitize_label(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Za-z0-9_\-\.]", "", s)
    return s or "asset"

def safe_replica_offset(node_ids_in_asset):
    if not node_ids_in_asset:
        return 1000
    mx = max(node_ids_in_asset)
    digits = max(3, len(str(abs(mx))))
    return 10 ** digits

def suffix_from_template(tmpl: str, asset_label: str, replica: int, asset_index: int) -> str:
    safe = sanitize_label(asset_label)
    return tmpl.replace("{asset_label}", safe).replace("{replica}", str(replica)).replace("{asset_index}", str(asset_index))

import re
import ipaddress

def network_available_hosts(cidr: str, reserve_first: int = 0, reserve_last: int = 0):
    if not cidr:
        return []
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
    """
    Return the CIDR for the subnet 'offset' steps after base_cidr, keeping the same prefix.
    Example: cidr_offset('10.20.0.0/24', 2) -> '10.20.2.0/24'
    """
    net = ipaddress.ip_network(base_cidr, strict=False)
    if net.version != 4:
        raise ValueError("Only IPv4 CIDRs supported")
    block_size = 1 << (32 - net.prefixlen)
    start = int(net.network_address) + offset * block_size
    max_start = (1 << 32) - block_size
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
    return (
        tmpl.replace("{asset_label}", safe)
            .replace("{replica}", str(replica))
            .replace("{asset_index}", str(asset_index))
    )


def cidr_overlaps(a: str, b: str) -> bool:
    try:
        na = ipaddress.ip_network(a, strict=False)
        nb = ipaddress.ip_network(b, strict=False)
        return na.overlaps(nb)
    except Exception:
        # malformed => be conservative
        return True

def first_non_overlapping_cidr(template_cidr: str, existing_cidrs: list[str], start_offset: int = 1) -> str:
    """
    Starting from template_cidr, try offset=start_offset, start_offset+1, ...
    Returns the first CIDR that does NOT overlap any in existing_cidrs.
    Keeps the same prefix length as template_cidr.
    """
    offset = max(0, int(start_offset))
    while True:
        candidate = cidr_offset(template_cidr, offset)
        if not any(cidr_overlaps(candidate, x) for x in existing_cidrs if x):
            return candidate
        offset += 1

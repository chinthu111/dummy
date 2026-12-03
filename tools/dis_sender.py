#!/usr/bin/env python3
"""DIS test sender for link_behaviour_model.

Sends DIS 7 EntityState PDUs over UDP so link_behaviour_model (dis_interface.py)
sees moving entities. Entity 1 (plexosA) stays at the origin; entity 2
(plexosB) moves along the x axis from --near to --far and back. With the
default threshold of 1000 m in config.yml the simple link model will bring
the link up, keep it up (linkUpdate) and take it down as the distance grows.

Examples (inside the commander container):
    python /opt/sodens/tools/dis_sender.py                      # one out-and-back pass
    python /opt/sodens/tools/dis_sender.py --cycles 3 --stop    # 3 passes, then StopFreeze PDU
    python /opt/sodens/tools/dis_sender.py --static 500         # keep both at 500 m apart
"""
import argparse
import socket
import time
from io import BytesIO

from opendis.DataOutputStream import DataOutputStream
from opendis.dis7 import EntityStatePdu, StopFreezePdu


def encode(pdu) -> bytes:
    buf = BytesIO()
    pdu.serialize(DataOutputStream(buf))
    return buf.getvalue()


def entity_state(entity_id: int, name: str, x: float, y: float = 0.0, z: float = 0.0,
                 vx: float = 0.0) -> bytes:
    pdu = EntityStatePdu()
    pdu.entityID.siteID = 1
    pdu.entityID.applicationID = 1
    pdu.entityID.entityID = entity_id
    pdu.marking.setString(name)
    pdu.entityLocation.x = x
    pdu.entityLocation.y = y
    pdu.entityLocation.z = z
    pdu.entityLinearVelocity.x = vx
    return encode(pdu)


def positions(near: float, far: float, step: float, cycles: int):
    """Yield x positions of entity 2: near -> far -> near, `cycles` times."""
    for _ in range(cycles):
        x = near
        while x < far:
            yield x
            x += step
        while x > near:
            yield x
            x -= step
    yield near


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="link_behaviour_model address")
    parser.add_argument("--port", type=int, default=3001, help="DIS UDP port (config.yml: port)")
    parser.add_argument("--interval", type=float, default=2.0,
                        help="seconds between position updates (keep >= 2 x refresh_rate)")
    parser.add_argument("--near", type=float, default=200.0, help="closest distance in metres")
    parser.add_argument("--far", type=float, default=2000.0, help="furthest distance in metres")
    parser.add_argument("--step", type=float, default=200.0, help="metres moved per update")
    parser.add_argument("--cycles", type=int, default=1, help="number of out-and-back passes")
    parser.add_argument("--static", type=float, default=None,
                        help="keep entity 2 at this fixed distance (Ctrl+C to stop)")
    parser.add_argument("--stop", action="store_true",
                        help="send a StopFreeze PDU at the end (stops the DIS interface)")
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    target = (args.host, args.port)

    def send_pair(x2: float) -> None:
        # one PDU per entity; link_behaviour_model reads one PDU per refresh
        sock.sendto(entity_state(1, "plexosA", 0.0), target)
        sock.sendto(entity_state(2, "plexosB", x2), target)
        print(f"plexosA=(0,0,0)  plexosB=({x2:.0f},0,0)  distance={x2:.0f} m", flush=True)

    try:
        if args.static is not None:
            while True:
                send_pair(args.static)
                time.sleep(args.interval)
        else:
            for x2 in positions(args.near, args.far, args.step, args.cycles):
                send_pair(x2)
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("interrupted")

    if args.stop:
        sock.sendto(encode(StopFreezePdu()), target)
        print("sent StopFreeze PDU")


if __name__ == "__main__":
    main()

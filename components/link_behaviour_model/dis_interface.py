# Original lines 1-14 are not visible in the supplied pictures.

import traceback
from typing import Tuple, Union
import socket
import time
from threading import Thread, Event
import tools
from opendis.PduFactory import createPdu
from colorama import Fore as FG
from colorama import init as color_init
color_init(autoreset=True)


KILL_EVENT = Event()
ID_TO_NAME = {}
POSITIONS = {}
VELOCITIES = {}
ORIENTATIONS = {}


class DisInterfaceStatus:
    """ Tracker for DIS interface state.
    This gives info whether the interface is running(UDP socket opened) or not
    """
    status: str = 'not_running'  # or 'running'


def start_interface() -> None:
    """start_interface: Open an UDP connection to start listening for
    incoming DIS PDUs.

    Once opened, the UDP socket should remain opened. To achieve this, the
    socket is opened in a function which runs indefinitely in a separate
    thread. For stopping and closing the DIS interface, this function constantly
    listen for event from an Threading.Event object to be set.
    """
    port = tools.PORT

    def __start_and_keep_alive():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.5)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('', port))

        log_msg = 'Started listening for incoming DIS PDUs from UDP socket '
        log_msg += f'on port {port}\n'
        print(FG.GREEN + log_msg)

        __sec = tools.REFRESH_RATE

        while not KILL_EVENT.is_set():
            # if reading data from UDP socket goes wrong, we want to normally
            # break out of the while loop so that the DIS status is marked as
            # 'not_running'
            try:
                __refresh_data(sock)
            except Exception:  # pylint: disable=broad-exception-caught
                print(FG.RED + 'An error occurred while refreshing DIS data.')
                print(FG.RED + traceback.format_exc())
                break

            if __sec == 0:
                continue
            time.sleep(__sec)
        # if we break out the while loop, then UDP socket is being closed
        # and the DIS interface must be marked as not running
        DisInterfaceStatus.status = 'not_running'

    thr = Thread(target=__start_and_keep_alive)
    thr.start()
    DisInterfaceStatus.status = 'running'


def get_status() -> str:
    """get_status Get status of DIS interface, e.g. running or not running

    Returns:
        str: actual status of the DIS interface
    """
    return DisInterfaceStatus.status


def __refresh_data(sock: socket.socket):
    data = None
    try:
        data = sock.recv(1024)
    except TimeoutError:
        pass

    if data is not None:
        pdu = createPdu(data)
        assert pdu is not None

        pdu_type = pdu.__class__.__name__

        if pdu_type == 'EntityStatePdu':
            _id = pdu.entityID.entityID
            POSITIONS[_id] = (
                pdu.entityLocation.x,
                pdu.entityLocation.y,
                pdu.entityLocation.z
            )
            VELOCITIES[_id] = (
                pdu.entityLinearVelocity.x,
                pdu.entityLinearVelocity.y,
                pdu.entityLinearVelocity.z
            )
            ORIENTATIONS[_id] = (
                pdu.entityOrientation.psi,
                pdu.entityOrientation.theta,
                pdu.entityOrientation.phi
            )

            ID_TO_NAME[_id] = pdu.marking.charactersString()

            if tools.LOG_LEVEL == 'debug':
                __print_data(_id, 'position')

        elif pdu_type == 'StartResumePdu':
            # TODO @Godel: define a concrete action here, may be all links up?
            world_time = pdu.realWorldTime
            sim_time = pdu.simulationTime
            if tools.LOG_LEVEL == 'debug':
                log_msg = 'We Received a Start/Resume PDU at:\n\tWorld time: '
                log_msg += f'{world_time}, Simulation time: {sim_time}'
                print(FG.GREEN + log_msg)
            return
        elif pdu_type == 'StopFreezePdu':
            # TODO @Godel: here we stop close the socket and stop DIS interface
            # which makes it impossible to receive DIS PDUs afterward. Consider
            # resetting the network here, e.g. put all links down.
            stop_interface()
            if tools.LOG_LEVEL == 'debug':
                world_time = pdu.realWorldTime
                print(FG.GREEN + 'We Received a Stop/Freeze PDU at:')
                print(FG.GREEN + f'\tWorld time: {world_time}')


def __print_data(recv_id: int, data_name: str = 'position') -> None:
    data = dict(sorted(POSITIONS.items()))
    if data_name.lower() in ('velocity', 'velocities'):
        data = dict(sorted(VELOCITIES.items()))
    elif data_name.lower() == ('orientation', 'orientations'):
        data = dict(sorted(ORIENTATIONS.items()))

    msg = '\n================== Last Received DIS Data ==================\n'
    entity_name = ID_TO_NAME[recv_id]
    msg += f'PAXSEM Entity ID {recv_id}({entity_name}) {data_name}: '
    for val in data[recv_id]:
        msg += f'{val:.2f}  '
    print(msg)

    msg = '\n================== Actual List of all DIS Data ==================\n'
    for _id, values in data.items():
        entity_name = ID_TO_NAME[_id]
        msg += f'PAXSEM Entity ID {_id}({entity_name}) {data_name}: '
        for val in values:
            msg += f'{val:.2f}  '
        msg += '\n'
    print(msg)


def stop_interface() -> None:
    """stop_interface This function stops DIS interface.
    """
    KILL_EVENT.set()
    print(FG.YELLOW + 'DIS interface stopped, UDP socket closed')


def get_entities() -> list:
    """get_entities
    Return a list of IDs for available entities
    """
    entities_lst = []

    for _id, _ in POSITIONS.items():
        entities_lst.append(_id)

    return entities_lst


def get_position(entity_id: int) -> Union[Tuple[float], None]:
    """get_position Get position of an entity

    Args:
        entity_id (int): Unique Entity ID as given in the network topology

    Returns:
        Tuple[float] | None: Position(cartesian coordinates) of the entity in
                            the world, or None if the entity is not available.
    """
    dis_entity_id = tools.ID_MAPPING.get(entity_id, entity_id)
    for _id, pos in POSITIONS.items():
        if _id == dis_entity_id:
            return pos

    if tools.LOG_LEVEL == 'debug':
        msg = f'[WARNING]: Network entity with ID {entity_id} not yet found '
        msg += 'in received DIS data. Returning None as position!!'
        print(FG.YELLOW + msg)
    return None


def get_velocity(entity_id: int) -> Union[Tuple[float], None]:
    """get_velocity Get the actual velocity of an entity

    Args:
        entity_id (int): unique entity ID as given in the network topology

    Returns:
        Tuple[float] | None: Velocity vector of the entity in the world, or None
                            if the entity is not available
    """
    dis_entity_id = tools.ID_MAPPING.get(entity_id, entity_id)
    for _id, vel in VELOCITIES.items():
        if _id == dis_entity_id:
            return vel

    if tools.LOG_LEVEL == 'debug':
        msg = f'[WARNING]: Network entity with ID {entity_id} not yet found '
        msg += 'in received DIS data. Returning None as velocity!!'
        print(FG.YELLOW + msg)
    return None


def get_orientation(entity_id: int) -> Union[Tuple[float], None]:
    """get_orientation Get the actual orientation of an entity

    Args:
        entity_id (int): unique entity ID as given in the network topology

    Returns:
        Tuple[float] | None: Orientation angles of the entity in the world,
                            or None if the entity is not available
    """
    dis_entity_id = tools.ID_MAPPING.get(entity_id, entity_id)
    for _id, ori in ORIENTATIONS.items():
        if _id == dis_entity_id:
            return ori

    if tools.LOG_LEVEL == 'debug':
        msg = f'[WARNING]: Network entity with ID {entity_id} not yet found '
        msg += 'in received DIS data. Returning None as orientation!!'
        print(FG.YELLOW + msg)
    return None


if __name__ == '__main__':
    try:
        start_interface()
        time.sleep(20)
    except KeyboardInterrupt:
        print(FG.YELLOW + 'Exit on user request')
    stop_interface()

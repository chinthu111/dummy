# The original header (lines 1-12) is not fully visible in the supplied pictures.

import os
import sys
from typing import List
import yaml

PRJ_ROOT_FOLDER = os.path.dirname(os.path.realpath(__file__))


def _find_scenario_commander() -> str:
    """Locate the scenario_commander sources.

    Order: $SCENARIO_COMMANDER_DIR, a sibling folder (components/ layout),
    then a sub-folder (legacy layout).
    """
    candidates = [
        os.environ.get('SCENARIO_COMMANDER_DIR', ''),
        os.path.join(os.path.dirname(PRJ_ROOT_FOLDER), 'scenario_commander'),
        os.path.join(PRJ_ROOT_FOLDER, 'scenario_commander'),
    ]
    for path in candidates:
        if path and os.path.isdir(path):
            return os.path.realpath(path)
    raise ImportError(
        'scenario_commander not found; set SCENARIO_COMMANDER_DIR')


# scenario_commander is imported as a package, and its modules import each
# other by top-level name (e.g. 'utilities.utils'), so both its parent folder
# and the folder itself have to be on sys.path.
# pylint: disable=wrong-import-position
_SC_DIR = _find_scenario_commander()
for _path in (os.path.dirname(_SC_DIR), _SC_DIR):
    if _path not in sys.path:
        sys.path.append(_path)
from scenario_commander.topologyManager.manager import TopologyManager  # noqa
from scenario_commander.linkCommander.linkCommander import LinkManager  # noqa
from scenario_commander.utilities.utils import NW_CHARACTERISTICS  # noqa: E402


def load_config() -> dict:
    """
    Load the configuration file (config.yml).

    Path: $LBM_CONFIG if set, else ./config/config.yml relative to the
    working directory, else config/config.yml next to this file.
    """
    config_file: str = os.environ.get('LBM_CONFIG', '')
    if not config_file:
        config_file = './config/config.yml'
        if not os.path.isfile(config_file):
            config_file = os.path.join(PRJ_ROOT_FOLDER, 'config', 'config.yml')
    with open(config_file, mode='r', encoding='utf-8') as stream:
        config = yaml.safe_load(stream)
        return config


CONFIG: dict = load_config()
TOPOLOGY_PATH: str = CONFIG.get('topology', 'config/topology.json')
PORT: int = CONFIG.get('port', 3001)
REFRESH_RATE: int = CONFIG.get('refresh_rate', 2)
LOG_LEVEL: str = CONFIG.get('log_level', 'info')
ID_MAPPING: dict = CONFIG.get('id_mapping', {})
SEND_NETSIM_COMMANDS: bool = CONFIG.get('send_netsim_cmd', False)
LINK_MODEL_DEFINITIONS: dict = CONFIG['link_model_definitions']


def get_topology_mgr(debug=False) -> TopologyManager:
    """get_topology_mgr _summary_
    """
    return TopologyManager(TOPOLOGY_PATH, debug=debug)


def get_link_mgr(
        send_cmd: dict, debug: bool = False, load_topo: bool = False,
        init_links_down: bool = False) -> LinkManager:
    """get_link_mgr _summary_

    Args:
        send_cmd (dict): _description_
        debug (bool, optional): _description_. Defaults to False.
        load_topo (bool, optional): _description_. Defaults to False.
        init_links_down (bool, optional): _description_. Defaults to False.

    Returns:
        TopologyManager: _description_
    """
    topo_mgr = get_topology_mgr(debug=debug)
    return LinkManager(
        topo_mgr, debug=debug, send_commands=send_cmd,
        init_load_topology=load_topo, init_links_down=init_links_down
    )


def get_point_to_point_links() -> List[dict]:
    """get_point_to_point_links _summary_

    Returns:
        list[dict]: a python list containing all point-to-point link definitions
    """
    topo_mgr = get_topology_mgr()
    return topo_mgr.get_point_to_point_link()


def get_default_characteristics(network_id: int) -> dict:
    """get_default_characteristics Given a network ID, get its default
    characteristics as defined in the topology file

    Args:
        network_id (int): The network ID

    Returns:
        dict: default network characteristics as key value pairs
    """
    topo_mgr = get_topology_mgr()

    default_char = {}
    for item in NW_CHARACTERISTICS:
        key = item['name']
        val = topo_mgr.get_nw_characteristic_default_value(network_id, key)
        default_char[key] = val

    return default_char

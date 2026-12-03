#!/usr/bin/python3
# -*- coding: utf-8 -*-

"""
Created on Tue Aug  3 09:27:59 2022

@auth: drch150
"""
# =============================================================================
# Import Packages
# =============================================================================
import argparse
import atexit
import sys
from typing import Union, List, Dict
from colorama import init as color_init
from colorama import Fore as FG
# from colorama import Back as BG
from colorama import Style
import utilities.utils as utils
from topologyManager.manager import TopologyManager
from linkCommander.linkCommander import LinkManager
import ascii_figures as ascii_figs

color_init(autoreset=True)

# =============================================================================
# Define Global Variables
# =============================================================================
DESCRIPTION = 'Commanding Links'

CMD_ARGS = argparse.Namespace()

OPTIONS = '''
    ------------------- Options for Links -----------------
    1  - All Point-to-Point links up. All networks are
         initialized with the default characteristics
    2  - All Point-to-Point links down. All networks are
         initialized with the default characteristics
    3  - Bring up a specific point-to-point link
    4  - Update a specific link, change its network characteristics
    5  - Bring down a specific point-to-point link

    ----------------- Options for Networks --------------
    6  - Network up; bring up a specific network
    7  - Update the characteristics of a specific network
    8  - Network down; bring down a specific network

    ----------------- Options for Nodes -----------------
    9  - Connect a specific node. Default network characteristics will be
         applied to each of the links connected to this node
    10 - Disconnect a specific node

    ------------------ Status Queries ------------------
    11 - Get and print states for all point-to-point links
    12 - Get and print the state for a specific point-to-point link
    13 - Node state; get states for links connected to a specific node

    ------------------ Other Options -------------------
    q  - Quit

Select an option:
'''


# =============================================================================
# Read Input from command Line
# =============================================================================
def read_cmd_arguments(
        description=DESCRIPTION,
        args: Union[list, None] = None) -> argparse.Namespace:
    if args is None:
        args = sys.argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '-t', '--topology', type=str, required=True,
        help='path to the topology file to load'
    )
    parser.add_argument(
        '-l', '--load', action='store_true', help='use this parameter to load'
    )
    parser.add_argument(
        '-g', '--graph', action='store_true',
        help='use this parameter to enable netgraph to display changes'
    )
    parser.add_argument(
        '--print-full-state', action='store_true',
        help='When printing link state, print all link parameters. '
             'Otherwise, print only link bandwidth and latency'
    )
    parser.add_argument(
        '-s', '--send-netsim-commands', action='store_true',
        help='Should we send command to the Netsim API instead of faking those?'
    )
    parser.add_argument(
        '-v', '--verbose', action='store_true',
        help='Print a lot of output? Default is False'
    )
    return parser.parse_args(args)


def item_is_available(item_id: str, item_type: str, item_list: list = []):
    if item_id.isnumeric():
        if len(item_list):
            return int(item_id) in item_list
        elif item_type == 'node':
            return int(item_id) in NETWORK_NODES
        elif item_type == 'network':
            return int(item_id) in SIM_NETWORKS
    else:
        return False


def print_link_states(
        link_list: List[dict], print_full_state: bool = False) -> None:
    header = '\n' + 'Start ID'.ljust(13) + 'End ID'.ljust(13)
    header += 'Network ID'.ljust(13) + 'State'.ljust(13)

    if not print_full_state:
        header += 'Bandwidth'.ljust(13) + 'Latency'.ljust(13)
        header += 'Resources'.ljust(13)
    else:
        for item in utils.NW_CHARACTERISTICS:
            name = item['name']
            short_name = item.get('abbreviation', name)
            header += short_name.ljust(13)

    dash = '-' * len(header)
    print(header + '\n' + dash)

    for link in link_list:
        state = str(link.get('state', link.get('type', 'UNKNOWN')))
        if state in ('UP', 'linkUp', 'linkUpdate'):
            color = FG.GREEN
        elif state == 'UNKNOWN':
            color = FG.YELLOW
        else:  # 'DOWN' or 'linkDown'
            color = ''

        to_print = str(link['startId']).ljust(13)
        to_print += str(link['endId']).ljust(13)
        to_print += str(link['networkId']).ljust(13)
        to_print += state.ljust(13)

        if not print_full_state:
            to_print += str(link.get('bandwidth', '---')).ljust(13)
            to_print += str(link.get('latency', '---')).ljust(13)
            to_print += str(link.get('resources', '---')).ljust(13)
        else:
            for item in utils.NW_CHARACTERISTICS:
                name = item['name']
                to_print += str(link.get(name, '---')).ljust(13)

        print(color + to_print + Style.RESET_ALL)


def prompt_and_print_link_states(link_mgr: LinkManager, selection):
    print('\nFetching link states...')
    # TODO: implement this also for LDLEP and Nexen

    chosen_links = []
    if selection == '12':
        link_def = get_link_definition_from_user(link_mgr)
        if not link_def:
            return
        chosen_links.append(link_def)
    if selection == '13':
        node_id = get_nodeID_from_user('fetch the state')
        if node_id is None:
            return
        all_links = link_mgr.topology_mgr.get_point_to_point_link()
        for link in all_links:
            if link['startId'] == node_id or link['endId'] == node_id:
                chosen_links.append(link)

    chosen_links_str = [
        '-'.join([
            str(link['startId']), str(link['endId']), str(link['networkId'])
        ])
        for link in chosen_links
    ]
    resp = link_mgr.netsim_mgr.get_state(chosen_links)

    if isinstance(resp, list):
        print_link_states(resp, print_full_state=CMD_ARGS.print_full_state)
    else:  # got state from the REST API
        if len(chosen_links_str) == 0:
            links_to_print = resp.get('links', [])
        else:
            links_to_print = [
                link for link in resp.get('links')
                if '-'.join([
                    str(link['startId']), str(link['endId']),
                    str(link['networkId'])
                ])
                in chosen_links_str
            ]

        print_link_states(
            links_to_print, print_full_state=CMD_ARGS.print_full_state
        )


def get_user_input_for_network_characteristics(
        link_mgr: LinkManager, nw_id: int, new_state: str):
    nw_characteristics = {}

    for item in utils.NW_CHARACTERISTICS:
        name = item['name']
        unit = item['unit']
        max_val_msg = ''
        bandwidth = -1
        if name == 'bandwidth':
            actual_val = link_mgr.topology_mgr.get_nw_max_bandwidth(nw_id)
            if actual_val is not None:
                if bandwidth < 0 or bandwidth > actual_val:
                    bandwidth = actual_val
                max_val_msg = f', max value({bandwidth})'

        def_val = link_mgr.topology_mgr.get_nw_characteristic_default_value(
            nw_id, name
        )
        if new_state == 'linkUp':
            default_msg = f', leave empty to apply the default({def_val})'
        else:  # 'linkUpdate'
            default_msg = ', leave empty to keep the actual value'
        to_prompt = f'Enter {name} in {unit}{max_val_msg}{default_msg}: '
        val = input(to_prompt).strip()
        if len(val) and val.isnumeric():
            nw_characteristics[name] = int(val)

    return nw_characteristics


def get_link_definition_from_user(
        link_mgr: LinkManager) -> Union[Dict[str, int], None]:
    msg = f'Available nodes IDs: {str(NETWORK_NODES)[1:-1]}\n'
    msg += f'Available network IDs: {str(SIM_NETWORKS)[1:-1]}'
    print(msg)

    prompt_msgs = ('first node ID', 'second node ID', 'link\'s network ID')
    link_def = {'startId': -1, 'endId': -1, 'networkId': -1}
    end_node_list = set()
    nw_id_list = set()

    for msg, key in zip(prompt_msgs, link_def.keys()):
        item_type = msg.split()[1]
        user_input = input(f'Enter the {msg}: ').strip()

        list_to_check = []
        if msg == 'second node ID':
            list_to_check = list(end_node_list)
        elif msg == 'link\'s network ID':
            list_to_check = list(nw_id_list)

        item_not_avail = not item_is_available(
            user_input, item_type, list_to_check
        )

        while item_not_avail:
            retry_msg = f'You entered \'{user_input}\' which is not available '
            retry_msg += f'in the list {str(list_to_check)[1:-1]}.\n'
            retry_msg += f'Try again, enter the {msg}. Leave empty to '
            retry_msg += 'return to the main menu: '
            user_input = input(FG.RED + retry_msg + Style.RESET_ALL).strip()
            if len(user_input) == 0:
                print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
                return
            item_not_avail = not item_is_available(
                user_input, item_type, list_to_check
            )

        nodeID = int(user_input)
        link_def[key] = nodeID

        if msg == 'first node ID':
            for link in link_mgr.topology_mgr.get_point_to_point_link():
                if link['startId'] == nodeID:
                    end_node_list.add(link['endId'])
                if link['endId'] == nodeID:
                    end_node_list.add(link['startId'])
            end_node_msg = f'Node {nodeID} can establish connection to '
            end_node_msg += f'the following nodes: {str(end_node_list)[1:-1]}.'
            print(FG.GREEN + end_node_msg + Style.RESET_ALL)
        elif msg == 'second node ID':
            start_id = link_def['startId']
            end_id = link_def['endId']
            for link in link_mgr.topology_mgr.get_point_to_point_link():
                if link['startId'] == start_id and link['endId'] == end_id:
                    nw_id_list.add(link['networkId'])
            nw_msg = f'Nodes {start_id} and {end_id} can be connected '
            nw_msg += f'via the following networks: {str(nw_id_list)[1:-1]}.'
            print(FG.GREEN + nw_msg + Style.RESET_ALL)
    return link_def


def prompt_and_change_link_state(link_mgr: LinkManager, selection: str):
    if selection == '3':
        new_state = 'linkUp'
    elif selection == '4':
        new_state = 'linkUpdate'
    else:
        new_state = 'linkDown'

    link_def = get_link_definition_from_user(link_mgr)

    if link_def is None:
        return

    resp = link_mgr.netsim_mgr.get_state([link_def])
    link_to_check = {}
    state = ''
    if isinstance(resp, dict):  # when command are sent to the REST API
        for link in resp['links']:
            start_match = link['startId'] == link_def['startId']
            end_match = link['endId'] == link_def['endId']
            network_match = link['networkId'] == link_def['networkId']
            if start_match and end_match and network_match:
                link_to_check = link
                state = link['state']
                break
    else:
        link_to_check = resp[0]
        state = link_to_check.get('type', state)
    if selection == '3':
        if state in ('UP', 'linkUp', 'linkUpdate'):
            msg = 'The requested link is already running with the following '
            msg += f'characteristics: {link_to_check}. \n'
            msg += 'Would you rather like to update it? yes/y or no/n. '
            msg += 'Leave empty to return to main menu: '
            user_input = input(FG.YELLOW + msg + Style.RESET_ALL).strip()
            if user_input.lower() in ('yes', 'y'):
                selection = '4'
                new_state = 'linkUpdate'
            else:
                print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
                return
    elif selection == '4':
        if state in ('DOWN', 'linkDown', 'UNKNOWN'):
            msg = 'The requested link is down. '
            msg += 'Would you rather like to bring it up? yes/y or no/n? '
            msg += 'Leave empty to return to main menu: '
            user_input = input(FG.YELLOW + msg + Style.RESET_ALL).strip()
            if user_input.lower() in ('yes', 'y'):
                selection = '3'
                new_state = 'linkUp'
            else:
                print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
                return

    update_nw = ''
    if selection == '3':
        prompt = 'Would you like to enter network characteristics that are '
        prompt += 'different from the default ones? yes/y or no/n: '
        update_nw = input(prompt).strip()
    elif selection == '4':
        update_nw = 'y'

    nw_characteristics = {}
    if update_nw.lower() in ('yes', 'y'):
        print('Enter network characteristics ...')
        nw_characteristics = get_user_input_for_network_characteristics(
            link_mgr, link_def['networkId'], new_state
        )

    reverse_link_msg = 'Would you also like to apply the same action to the '
    reverse_link_msg += 'link in the reverse direction? yes/y or no/n: '
    user_input = input(reverse_link_msg).strip()
    apply_reverse_link = False
    if user_input.lower() in ('yes', 'y'):
        apply_reverse_link = True

    if apply_reverse_link:
        link_mgr.change_link_state(
            link_def, new_state, nw_characteristics, apply_to_reverse_link=True
        )
    else:
        link_mgr.change_link_state(link_def, new_state, nw_characteristics)


def prompt_and_change_network_state(link_mgr: LinkManager, selection: str):
    if selection == '6':
        new_state = 'linkUp'
        action = 'bring up'
    elif selection == '7':
        new_state = 'linkUpdate'
        action = 'update'
    else:
        new_state = 'linkDown'
        action = 'bring down'

    action = new_state[4:].lower()
    prompt_msg = f'\nEnter the ID for the network you want to {action}.'
    prompt_msg += ' Available network IDs: '
    prompt_msg += f'{str(SIM_NETWORKS)[1:-1]}\n>> '

    user_input = input(prompt_msg).strip()
    item_not_avail = not item_is_available(user_input, 'network')

    while item_not_avail:
        retry_msg = f'You entered \'{user_input}\' which is not available in '
        retry_msg += 'the list of networks.\n'
        retry_msg += 'Try again, enter the network ID. Leave empty to '
        retry_msg += 'return to the main menu: '
        user_input = input(FG.RED + retry_msg + Style.RESET_ALL).strip()
        if len(user_input) == 0:
            print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
            return
        user_input = user_input
        item_not_avail = not item_is_available(user_input, 'network')

    network_id = int(user_input)

    links_list = [
        link for link in link_mgr.topology_mgr.get_point_to_point_link()
        if link['networkId'] == network_id
    ]
    links_str = [
        '-'.join([
            str(link['startId']), str(link['endId']), str(link['networkId'])
        ])
        for link in links_list
    ]
    resp = link_mgr.netsim_mgr.get_state(links_list)

    if isinstance(resp, list):
        all_are_down = all([
            link.get('type') == 'linkDown' for link in resp
        ])
        all_are_up = all([
            link.get('type') in ('linkUp', 'linkUpdate') for link in resp
        ])
    else:
        all_are_down = all([
            link.get('state') in ('DOWN', 'UNKNOWN') for link in resp['links']
            if '-'.join([
                str(link['startId']), str(link['endId']),
                str(link['networkId'])
            ])
            in links_str
        ])
        all_are_up = all([
            link.get('state') == 'UP' for link in resp['links']
            if '-'.join([
                str(link['startId']), str(link['endId']),
                str(link['networkId'])
            ])
            in links_str
        ])

    update_nw = ''
    if selection == '6' and all_are_up:
        msg = f'All links with network ID {network_id} are already up. '
        msg += 'Would you rather like to update them? yes/y or no/n. '
        msg += 'Enter no/n or leave empty to return to main menu: '
        update_nw = input(FG.YELLOW + msg + Style.RESET_ALL).strip()
        if update_nw.lower() in ('yes', 'y'):
            selection = '7'
            new_state = 'linkUpdate'
        else:
            print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
            return
    elif selection == '7' and all_are_down:
        msg = f'All links with network ID {network_id} are down. '
        msg += 'Would you rather like to bring them up? yes/y or no/n. '
        msg += 'Enter no/n or leave empty to return to main menu: '
        update_nw = input(FG.YELLOW + msg + Style.RESET_ALL).strip()
        if update_nw.lower() in ('yes', 'y'):
            selection = '6'
            new_state = 'linkUp'
        else:
            print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
            return

    user_characteristics = 'no'
    if selection == '6':
        prompt = 'Would you like to enter network characteristics that are '
        prompt += 'different from the default ones? yes/y or no/n: '
        user_characteristics = input(prompt).strip()
    elif selection == '7':
        user_characteristics = 'yes'

    nw_characteristics = {}
    if user_characteristics in ('yes', 'y'):
        print('Enter network characteristics ...')
        nw_characteristics = get_user_input_for_network_characteristics(
            link_mgr, network_id, new_state
        )

    link_mgr.change_network_state([network_id], new_state, nw_characteristics)


def get_nodeID_from_user(action: str) -> Union[int, None]:
    prompt_msg = f'Available nodes IDs: {str(NETWORK_NODES)[1:-1]} \n'
    prompt_msg += f'Enter the ID of the node want to {action}: '
    user_input = input(prompt_msg).strip()

    item_not_avail = not item_is_available(user_input, 'node')
    while item_not_avail:
        retry_msg = f'You entered \'{user_input}\' which is not available in '
        retry_msg += 'the list of nodes. \n'
        retry_msg += 'Try again, enter the node ID. Leave empty to '
        retry_msg += 'return to the main menu: '
        user_input = input(FG.RED + retry_msg + Style.RESET_ALL).strip()
        if len(user_input) == 0:
            print(FG.YELLOW + 'Nothing done' + Style.RESET_ALL)
            return
        item_not_avail = not item_is_available(user_input, 'node')

    return int(user_input)


def prompt_and_change_node_state(link_mgr: LinkManager, selection: str):
    action, new_state = '', ''
    if selection == '9':
        new_state = 'linkUp'
        action = 'connect'
    elif selection == '10':
        new_state = 'linkDown'
        action = 'disconnect'

    node_id = get_nodeID_from_user(action)
    if node_id is None:
        return

    links_list = [
        link for link in link_mgr.topology_mgr.get_point_to_point_link()
        if link['startId'] == node_id or link['endId'] == node_id
    ]
    links_str = [
        '-'.join([
            str(link['startId']), str(link['endId']), str(link['networkId'])
        ])
        for link in links_list
    ]
    resp = link_mgr.netsim_mgr.get_state(links_list)
    if isinstance(resp, list):
        node_disconnected = all([
            link.get('type') == 'linkDown' for link in resp
        ])
        node_connected = all([
            link.get('type') in ('linkUp', 'linkUpdate') for link in resp
        ])
    else:
        node_disconnected = all([
            link.get('state') in ('DOWN', 'UNKNOWN') for link in resp['links']
            if '-'.join([
                str(link['startId']), str(link['endId']),
                str(link['networkId'])
            ])
            in links_str
        ])
        node_connected = all([
            link.get('state') == 'UP' for link in resp['links']
            if '-'.join([
                str(link['startId']), str(link['endId']),
                str(link['networkId'])
            ])
            in links_str
        ])

    if selection == '9' and node_connected:
        msg = f'Node \'{node_id}\' is already fully connected, all links '
        msg += 'connected to it are up. \nNothing done.'
        print(FG.YELLOW + msg + Style.RESET_ALL)
        return
    elif selection == '10' and node_disconnected:
        msg = f'Node \'{node_id}\' is already fully disconnected, all links '
        msg += 'connected to it are down. \nNothing done.'
        print(FG.YELLOW + msg + Style.RESET_ALL)
        return

    link_mgr.change_node_state([node_id], new_state, nw_characteristics={})


def main(cmd_args: Union[list, None] = None):

    global CMD_ARGS
    CMD_ARGS = read_cmd_arguments(args=cmd_args)
    send_commands = {
        'nexen': False,
        'netsim': CMD_ARGS.send_netsim_commands,
        'lldlep': False
    }

    print(ascii_figs.linkCtrl_fig)
    print(f'Loading topology file: {CMD_ARGS.topology} ...')
    # topology_json: dict = utils.read_json(CMD_ARGS.topology)

    print('Processing topology ...')
    topology_mgr = TopologyManager(CMD_ARGS.topology, debug=False)
    global CONNECTION_MATRIX, NETWORK_NODES, SIM_NETWORKS
    CONNECTION_MATRIX = topology_mgr.get_connection_matrix()
    NETWORK_NODES = topology_mgr.get_node_id_list()
    SIM_NETWORKS = topology_mgr.get_network_id_list()

    print(f'   - Discovered network nodes (IDs): {NETWORK_NODES}')
    print(f'   - Discovered simulation networks (IDs): {SIM_NETWORKS}')

    print('Initializing LinkManager ...')
    link_mgr = LinkManager(
        topology_mgr, debug=CMD_ARGS.verbose, send_commands=send_commands,
        init_load_topology=CMD_ARGS.load, init_links_down=True
    )
    # atexit.register(link_mgr.close)  # in case of abnormal program termination

    while True:
        try:
            selection = input(utils.get_separation_line() + '\n' + OPTIONS)
        except KeyboardInterrupt:
            print(FG.GREEN + 'Exit on user request(Keyboard interrupt)')
            return
        if selection == '1':
            print('Sending all links up command ...')
            link_mgr.send_cmd_all_links_up()
        elif selection == '2':
            print('Sending all links down command ...')
            link_mgr.send_cmd_all_links_down()
        elif selection in ('3', '4', '5'):
            prompt_and_change_link_state(link_mgr, selection)
        elif selection in ('6', '7', '8'):
            prompt_and_change_network_state(link_mgr, selection)
        elif selection in ('9', '10'):
            prompt_and_change_node_state(link_mgr, selection)
        elif selection in ('11', '12', '13'):
            prompt_and_print_link_states(link_mgr, selection)
        elif selection.lower() == 'q':
            print(FG.GREEN + 'Exit on user request')
            return
        else:
            warn_msg = f'\n[WARNING]: Unrecognized option: \'{selection}\'\n'
            warn_msg += 'Please try again:'
            print(FG.YELLOW + warn_msg)


# =============================================================================
# Main Code
# =============================================================================
if __name__ == '__main__':
    main()
else:
    exc_msg = '[ERROR]: Hey, you shouldn\'t import this file, '
    exc_msg += 'but rather execute it directly'
    print(FG.RED + exc_msg + Style.RESET_ALL)

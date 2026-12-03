#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: lapa153, drch150
"""
# =============================================================================
# Import Packages
# =============================================================================
from typing import List, Dict
import pandas as pd
from topologyManager.manager import TopologyManager
from linkCommander.nexen.manager import NexemManager
from linkCommander.lldlep.manager import LldlepManager
from linkCommander.netsim.manager import NetSimManager
import utilities.utils as utils


# =============================================================================
# Define Manager
# =============================================================================
class LinkManager():
    global NODE_LLDLEP
    NODE_LLDLEP = ['49', '50', '81', '113']

    def __init__(self, topology_mgr: TopologyManager, **kwargs):
        self.topology_mgr: TopologyManager = topology_mgr

        known_init_params = (
            'debug', 'send_commands', 'all_links_down_end', 'link_simulator',
            'init_load_topology', 'init_links_down'
        )
        for input_param in kwargs:
            if input_param not in known_init_params:
                exc_msg = 'Unknown init parameter for creation '
                exc_msg += f'of LinkManager: {input_param}'
                raise KeyError(exc_msg)

        self.debug: bool = kwargs.get('debug', False)
        assert isinstance(self.debug, bool)

        self.send_commands: Dict[str, bool] = kwargs.get(
            'send_commands',
            {'nexen': False, 'netsim': False, 'lldlep': False}
        )

        self.all_links_down_end: bool = kwargs.get('all_links_down_end', False)
        self.link_simulator: str = kwargs.get('link_simulator', 'netsim')
        self.init_load_topology: bool = kwargs.get('init_load_topology', False)

        # TODO: I couldn't find any use of nexen_mgr and lldlep_mgr anywhere in
        #       the code. Remove them here?
        self.nexen_mgr = NexemManager(
            '10.255.0.100', 'thales', 'thales', '/home/thales',
            DEBUG=self.debug, sendCmds=self.send_commands['nexen']
        )
        self.lldlep_mgr = LldlepManager(
            NODE_LLDLEP, DEBUG=self.debug,
            sendCmds=self.send_commands['lldlep']
        )
        self.netsim_mgr = NetSimManager(
            self.topology_mgr.get_ip_addr_netsim_controller(),
            self.topology_mgr, debug=self.debug,
            send_commands=self.send_commands['netsim'],
            init_load_topology=self.init_load_topology
        )

        self.node_connected = True

        if kwargs.get('init_links_down', True):
            self.send_cmd_all_links_down()
            # TODO: should use reset endpoint of netsim API,
            # TODO: but doesn't work yet

    def send_cmds_to_links(self, df: pd.DataFrame):
        df = df.drop('timestamp', axis=1)
        netsim_batch = []

        for _, cmd in df.iterrows():
            cmd = cmd.dropna()
            if self.link_simulator == 'netsim':
                netsim_batch.append(cmd)
            # TODO: add possibility to distinguish different managers, e.g.
            # TODO: NEXEN, INTERSIM, LLDLEP
        if netsim_batch:
            self.netsim_mgr.send_batch(netsim_batch)

    def __generate_commands_for_all_links(self, new_link_state: str):
        action = new_link_state[4:].lower()
        print(f'Putting all links from topology {action}')
        link_list = self.topology_mgr.get_point_to_point_link()
        cmd_df = self.__generate_commands_for_links(
            link_list, new_link_state, nw_characteristics={}
        )
        return cmd_df

    def send_cmd_all_links_down(self):
        cmd_df = self.__generate_commands_for_all_links('linkDown')
        self.send_cmds_to_links(cmd_df)

    def send_cmd_all_links_up(self):
        cmd_df = self.__generate_commands_for_all_links('linkUp')
        self.send_cmds_to_links(cmd_df)

    def __generate_commands_for_networks(
            self, network_ids: List[int],
            new_link_state: str, nw_characteristics: Dict[str, int]):
        df = pd.DataFrame()
        all_links = self.topology_mgr.get_point_to_point_link()

        for link in all_links:
            nw_id = link['networkId']
            if nw_id in network_ids:
                cmd = {
                    'startId': link['startId'], 'endId': link['endId'],
                    'networkId': link['networkId'], 'type': new_link_state
                }
                for item, val in nw_characteristics.items():
                    cmd[item] = val
                row = pd.DataFrame(cmd, index=[0])
                df = pd.concat([df, row], ignore_index=True)
        df['timestamp'] = 0
        df = utils.set_col_as_int(df)
        return df

    def change_network_state(self, network_ids: List[int],
                             new_link_state: str, nw_characteristics: dict):
        action = new_link_state[4:].lower()
        print(f'Bringing network IDs {str(network_ids)[1:-1]} {action} ...')
        cmd_df = self.__generate_commands_for_networks(
            network_ids, new_link_state, nw_characteristics
        )
        self.send_cmds_to_links(cmd_df)

    def update_network_characteristics(
            self, network_ids: List[int], nw_characteristics: Dict[str, int]):
        msg = 'Updating characteristics for link '
        msg += f'{str(network_ids)[1:-1]} ...'
        print(msg)
        # we assume that only links(networks) that are 'UP' can be updated
        cmd_df = self.__generate_commands_for_networks(
            network_ids, 'linkUp', nw_characteristics
        )
        self.send_cmds_to_links(cmd_df)

    def __generate_commands_for_links(
            self, link_def_list: List[dict],
            new_link_state: str, nw_characteristics: Dict[str, int]):
        df = pd.DataFrame()

        for link_def in link_def_list:
            cmd = {
                'startId': link_def['startId'], 'endId': link_def['endId'],
                'networkId': link_def['networkId'], 'type': new_link_state
            }
            for item, val in nw_characteristics.items():
                cmd[item] = val

            row = pd.DataFrame(cmd, index=[0])
            df = pd.concat([df, row], ignore_index=True)
        df['timestamp'] = 0
        df = utils.set_col_as_int(df)
        return df

    def change_link_state(self, link_def: dict, new_link_state: str,
                          nw_characteristics: Dict[str, int],
                          apply_to_reverse_link: bool = False):
        action = new_link_state[4:].lower()
        msg = f'Bringing point-to-point link {str(link_def)[1:-1]} {action}...'
        print(msg)

        reverse_link_def = {
            'startId': link_def['endId'],
            'endId': link_def['startId'],
            'networkId': link_def['networkId'],
        }
        if apply_to_reverse_link:
            cmd_df = cmd_df = self.__generate_commands_for_links(
                [link_def, reverse_link_def],
                new_link_state, nw_characteristics
            )
        else:
            cmd_df = self.__generate_commands_for_links(
                [link_def], new_link_state, nw_characteristics
            )
        self.send_cmds_to_links(cmd_df)

    def change_node_state(self, node_ids: List[int],
                          new_state: str, nw_characteristics: Dict[str, int]):
        if new_state == 'linkUp':
            action = 'Connecting'
        else:
            action = 'Disconnecting'
        msg = f'{action} nodes {str(node_ids)[1:-1]} ...'
        print(msg)

        links_to_change = []

        all_links = self.topology_mgr.get_point_to_point_link()

        # search in topology for all the links that have the actual node as
        # start or end node, and connect/disconnect these links
        for link in all_links:
            if link['startId'] in node_ids or link['endId'] in node_ids:
                links_to_change.append(link)

        cmd_df = self.__generate_commands_for_links(
            links_to_change, new_state, nw_characteristics
        )
        self.send_cmds_to_links(cmd_df)

    def get_state(self):
        '''TODO: purpose is to call get state method implemented in each link
        manager, e.g. netsim_mgr.get_state(), nexem_mgr.get_state()
        '''
        raise NotImplementedError('Not yet implemented, please don\'t use')

    def close(self):
        if self.all_links_down_end:
            self.send_cmd_all_links_down()
        # TODO: should use reset endpoint of netsim API, but doesn't work yet

    '''
    TODO @Christian: what are the purposes of these two methods?
    How to write unit tests for them?
    '''
    '''def check_connection(self, nodeId, df_cmd, fakeResult=None):
        network_nodes = []
        interconnectivity_active = False

        if self.sendCommands['netsim']:
            resp = self.netSimManager.getState()
            links = None
            if resp is not None:
                links = [
                    x for x in resp['links']
                    if (x['state'] == 'UP')
                ]
            if links is not None:
                links = [
                    x for x in links if (x['startId'] == nodeId)
                    or (x['endId'] == nodeId)
                ]
        else:
            links = fakeResult

        nodeList = [int(str(n)+'001') for n in network_nodes]
        nodeList = [n for n in nodeList if n != nodeId]
        endId = NODE_LLDLEP_Endpoints[int(str(nodeId)[:-3])]

        if self.nodeConnected:
            if not links:
                if interconnectivity_active:
                    time.sleep(1)
                    self.nodeConnected = False
                    print('\n\nDISCONNECTED\n\n')
                    self.lldlepManager.connect_to_fr(
                        True, nodeId, endId, nodeList, NODE_LLDLEP_Endpoints
                    )
        else:
            if links:
                time.sleep(1)
                self.nodeConnected = True
                print('\n\nRECONNECTED\n\n')
                self.lldlepManager.connect_to_fr(
                    False, nodeId, endId, nodeList, NODE_LLDLEP_Endpoints
                )

    def put_down_interconnectivity(self):
        network_nodes = []
        global NODE_CONNECTION_CHECK
        nodeList = [int(str(n)+'001') for n in network_nodes]
        nodeList = [
            n for n in nodeList if n != NODE_CONNECTION_CHECK  # type: ignore
        ]
        endId = NODE_LLDLEP_Endpoints[
            int(str(NODE_CONNECTION_CHECK)[:-3])  # type: ignore
        ]
        self.lldlepManager.connect_to_fr(
            False, NODE_CONNECTION_CHECK, endId,  # type: ignore
            nodeList, NODE_LLDLEP_Endpoints
        )
        self.lldlepManager.link_down_inter(
            False, NODE_CONNECTION_CHECK, endId,  # type: ignore
            nodeList, NODE_LLDLEP_Endpoints
        )'''


# =============================================================================
# Debug Code
# =============================================================================
# if __name__ == '__main__':
#     pass

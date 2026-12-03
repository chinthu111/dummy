#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""
# =============================================================================
# Import Packages
# =============================================================================
import utilities.utils as utils
from typing import Union, List, Dict
from colorama import Fore as FG
from colorama import init as color_init
color_init(autoreset=True)


# =============================================================================
# Define topology Manager Object
# =============================================================================
class TopologyManager():
    def __init__(self, topo_file: str, debug: bool = False):
        self.debug: bool = debug
        self.topo_file = topo_file
        self.topology: dict = utils.read_json(self.topo_file)
        self.__build_connection_matrix()
        self.point_to_point_links: list = self.__compute_point_to_point_links()

    def __get_nodes_connected_to_network(self, notwork_id: int):
        connected_nodes = []
        for node in self.topology['nodes']:
            iface_to_plexos = [
                iface for iface in node['interfaces']
                if iface['name'] == 'toPlexos'
            ]
            for interface in iface_to_plexos:
                if notwork_id == interface['networkId']:
                    connected_nodes.append(node)
        if len(connected_nodes) == 0:
            raise Exception(f'No node connected to network {notwork_id}')
        return connected_nodes

    def __get_networks(self, node: dict):
        '''
        get for given node in the topology via which link nodes
        to which link networks they are connected to
        '''
        connectedLinkNetworks = []
        link_interfaces = [
            iface for iface in node['interfaces']
            if iface['name'] in ['toModem', 'toNetwork']
        ]
        node_id = node['id']
        for interface in link_interfaces:
            connectedLinkNodes = self.__get_nodes_connected_to_network(
                interface['networkId']
            )
            if len(connectedLinkNodes) > 1:
                link_lst = list(map(lambda cn: cn['id'], connectedLinkNodes))
                exec_msg = f'More than one link node ({link_lst}, ) '
                exec_msg += f'connected to network node: {node_id}'
                raise Exception(exec_msg)
            iface_to_link = [
                iface for iface in connectedLinkNodes[0]['interfaces']
                if iface['name'] in ['toModem', 'toNetwork']
            ]
            connectedLinkNetworks.extend([
                item['networkId'] for item in iface_to_link
            ])
        if self.debug:
            msg = f'    - node {node_id} is connected to '
            msg += f'Link(s) {connectedLinkNetworks}'
            print(msg)
        return connectedLinkNetworks

    def __build_connection_matrix(self):
        '''
        build the connection matrix deviated from the topology.
        The connection matrix will be a dictionary. The keys are the ids of
        available network nodes the value is a list of network ids
        '''
        avail_nodes = [
            node for node in self.topology['nodes'] if node['type'] == 'plexos'
        ]
        self.connection_matrix = {}
        for node in avail_nodes:
            self.connection_matrix[node['id']] = self.__get_networks(node)

    def get_connection_matrix(self) -> Dict[int, List[int]]:
        '''
        Get the connection matrix

        ### Parameters:

        ### Returns:
            - type: dict
            - desc: connection matrix which is a mapping between each node ID
            and the IDs of the links(networks) it is connected to

        ### Raise:
        '''
        return self.connection_matrix

    def get_node_id_list(self) -> List[int]:
        '''
        Get a list of IDs for all nodes in the topology. This only contains
        nodes where the key 'type' has the value of 'plexos'

        ### Parameters:

        Returns:
            - List: a list containing the IDs of all nodes in the entire
            network topology

        ### Raise:
        '''
        return list(self.connection_matrix.keys())

    def get_network_id_list(self) -> List[int]:
        '''
        Get a list of IDs for all network types in the topology

        ### Parameters:

        ### Returns:
            - List: a list containing the IDs of the links in the entire
            network topology

        ### Raise:
        '''
        # Why write a one liner that is not intuitive and hard to understand ?
        # return list(set(sum(self.connection_matrix.values(), [])))
        links = set()
        for conn_networks in self.connection_matrix.values():
            for nw_id in conn_networks:
                links.add(nw_id)
        return list(links)

    def __compute_point_to_point_links(self) -> list:
        ptp_links = []
        for node1, conn_links1 in self.connection_matrix.items():
            for node2, conn_links2 in self.connection_matrix.items():
                if node1 == node2:  # connection to itself --> skip it
                    continue
                for nw_id in conn_links1:
                    # two nodes connected connected to the same link(network)
                    # have a connection to each other
                    if nw_id in conn_links2:
                        link_def = {
                            'startId': node1,
                            'endId': node2,
                            'networkId': nw_id
                        }
                        ptp_links.append(link_def)
        return ptp_links

    def get_point_to_point_link(self) -> List[Dict[str, int]]:
        '''
        Compute for each node in the topology its connectivity to
        the neighboring nodes.

        ### Parameters:

        ### Returns:
            - List - A list of dict. Each dict contains the link description:
            'startId', 'endId', 'networkId'

        ### Raise:
        '''
        return self.point_to_point_links

    def get_topology(self) -> Dict:
        '''
        Get topology as python dict

        ### Parameters:

        ### Returns:
            - Dict: topology as python dict

        ### Raise:
        '''
        return self.topology

    def get_full_node_id_list(self) -> List[int]:
        '''
        Get full list of node IDs. This list includes all nodes, also those
        of type 'netsim_link', 'Traffic_Generator', ..etc

        ### Parameters:

        ### Returns:
            - List: topology as python list

        ### Raise:
        '''
        all_nodes = self.topology['nodes']
        return [node['id'] for node in all_nodes]

    def __get_list_of_item_with_type(self, item_list, type):
        elem_list = list((item for item in item_list if type in item['type']))
        if not elem_list:
            if self.debug:
                print(f'no item found matching type {type} found')
        return elem_list

    def get_node_traffic_controller(self):
        # TODO: not yet implemented
        msg = '[WARNING]: This method is not yet implemented, don\'t use it.'
        raise NotImplementedError(FG.YELLOW + msg)

    def get_nodes_with_role(self, role: str) -> List[dict]:
        '''
        Get a list of network nodes with a specific role identified by their
        corresponding type key in the topology

        ### Parameters:
            - role[str]: role of the network node to search for

        ### Returns:
            - List: all nodes with the defined role as python list

        ### Raise:
        '''
        nodes_with_roles = [
            node for node in self.topology['nodes']
            if node['type'] == role
        ]
        return nodes_with_roles

    def get_node_netsim_controller(self) -> dict:
        '''
        Get a list of network nodes with role 'netsim_runner'

        ### Parameters:

        ### Returns:
            - List: node with the defined role netsim_runner

        ### Raise:
            - Exception: in case there are more than one one node with this
            specific role
        '''
        netsim_runners = self.get_nodes_with_role('netsim_runner')
        if len(netsim_runners) > 1:
            raise Exception('More than on node with role netsim_runner')
        return netsim_runners[0]

    def get_traffic_generators(self) -> list:
        '''
        Get a list of traffic generators in the topology. This is done by
        fetching all nodes which type correspond to either 'traffic_generator'
        or 'compute_node' or 'mission_computer'.

        ### Parameters:

        ### Returns:
            - List: network nodes used as traffic generators
        '''
        names = ('traffic_generator', 'compute_node', 'mission_computer')
        tg_nodes = []
        for node in self.topology['nodes']:
            if node['type'].lower() in names:
                tg_nodes.append(node)

        return tg_nodes

    def get_ip_addr_netsim_controller(self) -> str:
        '''
        Get get IP address in management network for node with role
        netsim_runner

        ### Parameters:

        ### Returns:
            - str: IP address as string

        ### Raise:
        '''
        node = self.get_node_netsim_controller()
        mgr_address = node['interfaces'][0]['ipv4Addr']
        return utils.trim_netmask_from_IPAddress(mgr_address)

    def find_node_with_id_in_topology(self, node_id: int) -> dict:
        '''
        Find the node with a specific ID in the entire topology

        ### Parameters:
            - node_id[int]: ID of the node to search for

        ### Returns:
            - dict: description of the node as key value pairs(dict)

        ### Raise:
        '''
        for node in self.topology['nodes']:
            if node['id'] == node_id:
                return node
        msg = f'The requested node with ID {node_id} not found in topology'
        raise Exception(msg)

    def get_mgmt_address_to_node(self, node_id: int) -> str:
        '''
        Get the management IP address of a specific node given by its
        IP address

        ### Parameters:
            - node_id[int]: ID of the node to search for its management IP

        ### Returns:
            - str: Management IP address as string without the subnet mask

        ### Raise:
        '''
        node = self.find_node_with_id_in_topology(node_id)
        mgmt_interface = [
            iface for iface in node['interfaces'] if iface['name'] == 'mgmt'
        ]
        assert len(mgmt_interface) == 1
        mgmt_addr = mgmt_interface[0]['ipv4Addr']
        return mgmt_addr.split('/')[0]

    def get_operational_address_to_node(self, node_id: int) -> str:
        '''
        Get IP address of a node in LAN network. The node is given by its ID

        ### Parameters:
            - node_id[int]: ID of the node to search for its LAN IP

        ### Returns:
            - str: LAN IP address as string without the subnet mask

        ### Raise:
        '''
        node = self.find_node_with_id_in_topology(node_id)
        lan_interface = [
            iface for iface in node['interfaces'] if iface['name'] == 'to_Lan'
        ]
        assert len(lan_interface) == 1
        operational_addr = lan_interface[0]['ipv4Addr']
        return utils.trim_netmask_from_IPAddress(operational_addr)

    def get_nw_characteristic_default_value(
            self, network_id: int, name: str) -> int:
        '''
        Return the default value of the given network characteristic for the
        network specified by its ID. This default value is fetched from
        the topology file. If the default value is not defined in the topology
        file, a fallback value is used. Raise an Exception if the network
        characteristic name id unknown.

        ### Parameters:
            - network_id[int]: ID of the network to get the network
            characteristic
            - name[str]: Name of the network characteristic to fetch

        ### Returns:
            - int: Default value of the network characteristic as defined in
            the topology file or its fallback

        ### Raise:
            Exception: in case the given name for network characteristic is
            unknown
        '''
        for network in self.topology['networks']:
            if network['id'] == network_id:
                if 'defaults' in network and name in network['defaults']:
                    return network['defaults'][name]
                else:
                    for item in utils.NW_CHARACTERISTICS:
                        if item['name'] == name:
                            return item['fallback']
                break
        raise Exception(f'Unknown network characteristic name: {name}')

    def get_nw_max_bandwidth(self, network_id: int) -> Union[int, None]:
        '''
        Return the maximum bandwidth for the specified network as defined in
        the topology file

        ### Parameters:
            - network_id[int]: ID of the network to get the network
            characteristic

        ### Returns:
            - int|None: Maximum bandwidth for the specified network or None in
            case the topology file doesn't define this

        ### Raise:
        '''
        for network in self.topology['networks']:
            if network['id'] == network_id:
                return network.get('maximumBandwidth')

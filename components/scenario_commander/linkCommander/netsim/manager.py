#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: lapa153, drch150
"""
# =============================================================================
# Import Packages
# =============================================================================
import shutil
from typing import Union, List
import requests
import time
import pandas as pd
import utilities.utils as utils
from topologyManager.manager import TopologyManager
from colorama import Fore as FG
from colorama import init as color_init
color_init(autoreset=True)


# =============================================================================
# Define NetSim Manager Object
# =============================================================================
class NetSimManager():
    def __init__(self, netsim_ip: str, topology_mgr: TopologyManager,
                 debug=False, send_commands=True, init_load_topology=False):
        self.debug = debug
        self.send_commands = send_commands
        self.topology_mgr = topology_mgr
        self.all_links_states = self.topology_mgr.get_point_to_point_link()
        self.cmds_to_send = []
        self.runner_url = self.get_api_url(netsim_ip, port=5000)

        if not self.send_commands:
            print('    - netSim: sendCmds=False')
        else:
            if init_load_topology:
                self.load_topology()
            self.check_if_ready()
            self.get_links()

    def get_api_url(self, ip_address: str, port: int = 5000):
        return f'http://{ip_address}:{port}/api/v1_0'

    def load_topology(self):
        topology = self.topology_mgr.get_topology()
        if self.send_commands:
            resp = requests.post(
                f'{self.runner_url}/load', json=dict(topology)
            )
            resp.raise_for_status
            resp_json = resp.json()
            topo_name = resp_json.get('name', 'UNKNOWN_TOPOLOGY_NAME')
            if 'VALIDATION FAILED' in resp_json.values():
                err_msg = '[ERROR]: Netsim failed to validate topology '
                err_msg += f'named {topo_name}'
                raise Exception(FG.RED + err_msg)
            else:
                print(FG.GREEN + f'[INFO]: Topology {topo_name} loaded')
        elif self.debug:
            print(f'netSim: load {topology}')

    def check_if_ready(self, nbr_retries: int = 3):
        netsim_state = self.get_state()
        if self.send_commands and isinstance(netsim_state, dict):
            netsim_state = netsim_state['state']
            if netsim_state in ['READY', 'RUNNING']:
                print(f'    - NetSim: {netsim_state}')
            elif netsim_state == 'UNLOADED':
                print(f'NetSim: {netsim_state}: No topology loaded')
            elif netsim_state == 'VALIDATING':
                if nbr_retries > 1:
                    msg = f'NetSim: {netsim_state}: '
                    msg += f'Retrying again {nbr_retries} times'
                    print(msg)
                    time.sleep(2)
                    self.check_if_ready(nbr_retries - 1)
                else:
                    node_states = netsim_state['nodes']
                    exc_msg = '[ERROR]: Unable to validate topology. '
                    exc_msg += f'State of Netsim: {netsim_state}\n'
                    exc_msg += f'State of nodes: {node_states}'
                    raise Exception(FG.RED + exc_msg)
            else:
                raise Exception(f'Unknown state of Netsim: {netsim_state}')

    def get_links(self):
        # TODO: This name of this method is misleading since it returns nothing
        resp = self.get_state()

        if isinstance(resp, list):
            self.linkList = resp
        else:
            links = resp.get('links')
            df_links = pd.DataFrame()
            for link in links:
                df_row = pd.DataFrame(link, index=[0])
                df_links = pd.concat([df_links, df_row], ignore_index=True)
            df_links = df_links[
                ['startId', 'endId', 'networkId']
            ].drop_duplicates()
            self.linkList = list(df_links.apply(
                lambda x: f"{x['startId']}-{x['endId']}-{x['networkId']}",
                axis=1
            ))

    def get_state(self, link_defs: Union[List[dict], None] = None):
        if self.send_commands:  # get state from the API
            response = requests.get('{}/state'.format(self.runner_url))
            response.raise_for_status()
            return response.json()
        elif link_defs is not None and len(link_defs):
            states = []
            for link_1 in link_defs:
                for link in self.all_links_states:
                    n1_match = link_1['startId'] == link['startId']
                    n2_match = link_1['endId'] == link['endId']
                    nw_match = link_1['networkId'] == link['networkId']
                    if n1_match and n2_match and nw_match:
                        states.append(link)
            return states
        else:  # return internally managed list of states (fake state)
            return self.all_links_states

    def __set_defaults_linkUp(self, cmd: dict):
        network_id = cmd['networkId']
        for item in utils.NW_CHARACTERISTICS:
            def_val = self.topology_mgr.get_nw_characteristic_default_value(
                network_id, item['name']
            )
            cmd.setdefault(item['name'], def_val)
        return cmd

    def __generate_cmds_to_send(self, cmd_list: List[dict]):
        self.cmds_to_send.clear()  # empties the list first
        for cmd in cmd_list:
            cmd = dict(cmd)
            if cmd['type'] == 'linkUp':
                cmd = self.__set_defaults_linkUp(cmd)
            elif cmd['type'] == 'linkDown':
                for item in utils.NW_CHARACTERISTICS:
                    cmd.pop(item['name'], None)

            if self.send_commands:
                key = f"{cmd['startId']}-{cmd['endId']}-{cmd['networkId']}"
                if key in self.linkList:
                    self.cmds_to_send.append(cmd)
                else:
                    print(FG.RED + f'[ERROR]: link {key} does not exist')
            else:
                self.cmds_to_send.append(cmd)
                # actualize internally managed list of links
                for idx, link in enumerate(self.all_links_states):
                    n1_match = link['startId'] == cmd['startId']
                    n2_match = link['endId'] == cmd['endId']
                    nw_match = link['networkId'] == cmd['networkId']
                    if n1_match and n2_match and nw_match:
                        self.all_links_states[idx] = cmd

    def send_batch(self, cmd_list: List[dict]):
        self.__generate_cmds_to_send(cmd_list)

        if len(self.cmds_to_send):
            if self.send_commands:
                response = requests.post(
                    f'{self.runner_url}/commands', json=self.cmds_to_send
                )
                # response.raise_for_status()
                if self.debug:
                    print('netSim: batch responses:')
                    for link, resp in zip(self.cmds_to_send, response.json()):
                        txt = '   - {}-{} ({}): {}'.format(
                            str(link['startId']), str(link['endId']),
                            link['networkId'], link['type']
                        )
                        if 'bandwidth' in link.keys():
                            txt += f" bandwidth={link['bandwidth']}"
                        if 'latency' in link.keys():
                            txt += f" latency={link['latency']}"
                        txt += f' -> {resp}'
                        print(txt)
            elif self.debug:
                term_width = shutil.get_terminal_size()[0]
                print('\n', ' NETSIM STATE '.center(term_width, '='), sep='')
                for link in self.cmds_to_send:
                    print(link, '\n')
                print('\n')

    '''TODO @drch150: what is the purpose of this method?
    def sendCommand(self, cmd):
        cmd = dict(cmd)
        if cmd['type'] == 'linkUp':
            cmd = self.__set_defaults_linkUp(cmd)
        commands = [cmd]

        if self.sendCommands:
            response = requests.post(
                f'{self.runner_url}/commands', json=commands
            )
            response.raise_for_status()

            if self.debug and cmd['type'] in ['linkUp', 'linkDown']:
                state_resp = self.getState()
                assert isinstance(state_resp, dict)
                all_links = [
                    link for link in state_resp['links']
                    if (link['startId'] == cmd['startId'])
                    and (link['endId'] == cmd['endId'])
                    and (link['networkId'] == cmd['networkId'])
                ]
                txt = 'netSim: Link {}-{};{} -> '.format(
                    cmd['startId'], cmd['endId'], cmd['networkId']
                )
                if len(all_links):
                    resp = str(response)
                    if response.status_code == 200:
                        resp = 'Success'
                    else:
                        resp = str(response.json()[0])
                    txt += 'Result: ' + resp
                    txt += ' / Link state: ' + all_links[0]['state']
                else:
                    txt += 'Link does not exist'
                print(txt)
        elif self.debug:
            print(f'netSim: {cmd}')
    '''

    def send_command_to_all_links(self,
                                  cmd_type: str, nw_characteristics: dict):
        link_list = []
        for link in self.all_links_states:
            cmd = {}
            cmd['startId'] = link['startId']
            cmd['endId'] = link['endId']
            cmd['networkId'] = link['networkId']
            cmd['type'] = cmd_type
            for key, val in nw_characteristics.items():
                cmd[key] = val
            link_list.append(cmd)

        self.send_batch(link_list)

    def close(self):
        # TODO: replace this with reset when it is implemented
        self.send_command_to_all_links('linkDown', {})

    '''TODO: The purpose of this method is to call the reset endpoint of the
    netsim API, unfortunately, the API returns: requests.exceptions.HTTPError:
    404 Client Error: NOT FOUND for url
    '''
    def reset(self):
        msg = '[WARNING]: This method is not yet implemented, don\'t use it.'
        raise NotImplementedError(FG.YELLOW + msg)

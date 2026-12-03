#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: lapa153
"""
# =============================================================================
# Import Packages
# =============================================================================
import paramiko
import numpy as np


# =============================================================================
# Define Global Variables
# =============================================================================
PATH = 'configFiles'
NODE_DICT = {'111': 1,
             '112': 2,
             '211': 3,
             '212': 4,
             '213': 5,
             '311': 6,
             '312': 7,
             '411': 8,
             '501': 9,
             '121': 10,
             '122': 11,
             '221': 12,
             '222': 13,
             '223': 14,
             '321': 15,
             '322': 16,
             '421': 17,
             '601': 18,
             '701': 19,
             '41': 1,
             '42': 2,
             '73': 3,
             '74': 4,
             '75': 5,
             '105': 6,
             '106': 7,
             '137': 8,
             '161': 9,
             '49': 10,
             '50': 11,
             '81': 12,
             '82': 13,
             '83': 14,
             '113': 15,
             '114': 16,
             '145': 17,
             '193': 18,
             '225': 19}

NETWORK_DICT = {'10': 'IVDLA',  # IVDL_R
                '20': 'IVDLC',  # IVDL_NR
                '30': 'UHF',  # W_UHF
                '40': 'TDL',  # TDL
                '50': 'SLH',  # Long_Haul_Sat
                '60': 'STAC'}  # Tactical_Sat

REQUEST_TYPE_DICT = {'linkUp': 'Up',
                     'linkDown': 'Down',
                     # 'linkUpdate': 'Update'
                     }


# =============================================================================
# Define Functions
# =============================================================================
def format_node(node):
    node = str(node)
    if node[-3:] == '001':
        node = node[:-3]
    return node


def set_e_parameter(node_1, node_2):
    global NODE_DICT
    node_1 = format_node(node_1)
    node_2 = format_node(node_2)
    if (node_1 in NODE_DICT) and (node_2 in NODE_DICT):
        nodes = [NODE_DICT[str(n)] for n in [node_1, node_2]]
        e_param = '-e {}-{}'.format(*sorted(nodes))
        return e_param
    else:
        if node_1 not in NODE_DICT:
            print('Nexen Error: Nodes not in Dict: {}'.format(node_1))
        if node_2 not in NODE_DICT:
            print('Nexen Error: Nodes not in Dict: {}'.format(node_2))
        return None


def assemble_command(linkdict):
    global NETWORK_DICT
    global REQUEST_TYPE_DICT
    if linkdict is None:
        return None
    if linkdict['type'] in REQUEST_TYPE_DICT.keys():
        rtype = REQUEST_TYPE_DICT[linkdict['type']]  # command type
        e = set_e_parameter(linkdict['startId'], linkdict['endId'])  # node command section
        if e is not None:
            cmd = 'chtopo_scaf.sh {}'.format(e)  # initial command
            # if str(linkdict['networkId']) in NETWORK_DICT.keys():
            #     cmd += ' -s {}'.format(NETWORK_DICT[str(linkdict['networkId'])])
            if rtype in ['Up', 'Down']:
                cmd += ' -t {}'.format(rtype.lower())
            # if rtype in ['Update']:
            #     if 'latency' in linkdict.keys():
            #         if ~np.isnan(linkdict['latency']):
            #             cmd += ' -l {}'.format(linkdict['latency'])  # in milliseconds
            #     if 'bandwidth' in linkdict.keys():
            #         if ~np.isnan(linkdict['bandwidth']):
            #             cmd += ' -d {}'.format(int(linkdict['bandwidth']/1000))  # in kilobit
            return cmd
        else:
            return None
    else:
        return None


def split_cmd(cmd):
    global REQUEST_TYPE_DICT
    for k in ['type', 'startId', 'endId', 'networkId']:
        if k not in cmd.keys():
            print('Command not valid, missing {}: {}'.format(k, cmd.keys()))
            return None
    cmd_list = []
    if cmd['type'] in REQUEST_TYPE_DICT.keys():
        if 'bandwidth' in cmd.keys():  # Send linkdown command if bandwidth is set to 0
            if cmd['bandwidth'] == 0:
                cmd['type'] = 'linkDown'
        if cmd['type'] == 'linkDown':
            baseCmd = {k: cmd[k] for k in ['type', 'startId', 'endId', 'networkId']}
            cmd_list.append(baseCmd)
        else:
            if ('bandwidth' in cmd.keys()) or ('latency' in cmd.keys()):
                # If the command contains parameter, send multiple nexen commands
                baseCmd = {k: cmd[k] for k in ['startId', 'endId', 'networkId']}
                if cmd['type'] == 'linkUp':
                    cmd_list.append(create_cmd(baseCmd, cmd, 'type'))
                # add parameter commands
                # baseCmd['type'] = 'linkUpdate'
                # for key in ['bandwidth', 'latency']:
                #     if key in cmd.keys():
                #         cmd_list.append(create_cmd(baseCmd, cmd, key))
            else:  # if the command doesn't contain the bandwidth or latency
                cmd_list.append(cmd)
        return cmd_list
    else:
        return None


def create_cmd(baseCmd, cmd, key):
    command = baseCmd.copy()
    command[key] = cmd[key]
    return command


# =============================================================================
# Define Nexem Manager Object
# =============================================================================
class NexemManager():
    def __init__(self, ip, user, pw, path, DEBUG=False, sendCmds=True):
        self.debugActive = DEBUG
        self.sendCommands = sendCmds
        self.path = path
        self.__start_client(ip, user, pw, path)

    def __start_client(self, ip, user, pw, path):
        if self.sendCommands:
            try:
                self.client = paramiko.SSHClient()
                self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                self.client.connect(ip, 22, username=user, password=pw)
            except paramiko.ssh_exception.AuthenticationException as e:
                print('SSH Error: {}'.format(e))
            except paramiko.ssh_exception.NoValidConnectionsError as e:
                print('SSH Error: {}'.format(e))
            except:
                print('SSH Error Occured')
        else:
            print('    - Nexem: sendCmds=False')

    def __send_command_to_client(self, NexemCmd):
        if (self.sendCommands) and (NexemCmd is not None):
            try:
                stdin, stdout, stderr = self.client.exec_command('{}/{}'.format(self.path, NexemCmd))
                # if self.debugActive:
                #     print('stdout: {} / stderr: {}'.format(stdout.readlines(), stderr.readlines()))
                resp = stdout.readlines()
                return resp
            except paramiko.ssh_exception.AuthenticationException as e:
                print('\n\nNexen SSH Error: {}\n\n'.format(e))
            except paramiko.ssh_exception.NoValidConnectionsError:
                print('\n\nNexen SSH Error: Multiple connections attempts failed\n\n')
            except paramiko.ssh_exception.SSHException as e:
                print('\n\nNexen SSH Error: {}\n\n'.format(e))
            except:
                print('\n\nNexen SSH Error Occured\n\n')

    def send_command(self, cmd):
        cmd_list = split_cmd(cmd)
        if cmd_list is not None:
            NexemCmdList = [assemble_command(c) for c in cmd_list]
            txt = 'Nexen {}-{} {}: {}'.format(
                str(cmd['startId'])[:-3], str(cmd['endId'])[:-3],
                cmd['type'], str(NexemCmdList[0]))
            for NexemCmd in NexemCmdList:
                resp = self.__send_command_to_client(NexemCmd)
                if resp is not None:
                    txt += ' -> {}'.format(resp[0].strip('\n'))
            if self.debugActive:
                print(txt)

    def close(self):
        if self.sendCommands:
            self.client.close()

#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""
import time
import nomad
import pandas
from utilities.utils import *


# =============================================================================
# Define Global Variables
# =============================================================================


# =============================================================================
# Define Test Functions
# =============================================================================

# =============================================================================
# Define traffic generator Tool Class
# =============================================================================
class TrafficGeneratorTool():
    def __init__(self, cmd: pandas.DataFrame, operational_ip_address_lookup: dict, debug=True):
        self.debug = debug
        self.cmd = cmd
        self.operational_ip_address_lookup = operational_ip_address_lookup

    def cmd_has_entry(self, entry: str) -> bool:
        if entry in self.cmd:
            if self.cmd.notnull()[entry]:
                return True
        return False

    def cmd_entry_has_value(self, entry, value):
        if self.cmd_has_entry(entry):
            if self.cmd[entry] == value:
                return True
        return False


# =============================================================================
# Define Raw Class
# =============================================================================
class Raw(TrafficGeneratorTool):
    def __init__(self, cmd: pandas.DataFrame, operational_ip_address_lookup: dict, debug=True):
        super(Raw, self).__init__(cmd, operational_ip_address_lookup, debug)

        self.startId_cmd = self.__build_startid_command()
        self.endId_cmd = self.__build_endid_command()

    def __build_startid_command(self):
        return self.__build_command('cmdStartIds')

    def __build_endid_command(self):
        return self.__build_command('cmdEndIds')

    def __build_command(self, cmdEntry):
        raw_cmd = ''
        if super().cmd_has_entry(cmdEntry):
            raw_cmd += '{}'.format(self.cmd[cmdEntry])
        return raw_cmd

    def get_command_for_node(self, node):
        if node in self.cmd['startIds']:
            return self.startId_cmd
        if node in self.cmd['endIds']:
            return self.endId_cmd

    def get_logfile_for_node(self, node):
        return 'rawlog_{}.log'.format(self.cmd['flowId'])

    def get_name_for_node(self, node):
        return 'raw'


# =============================================================================
# Define Fping Class
# =============================================================================
class Fping(TrafficGeneratorTool):
    def __init__(self, cmd: pandas.DataFrame, operational_ip_address_lookup: dict, debug=True):
        super(Fping, self).__init__(cmd, operational_ip_address_lookup, debug)
        self.__check_input_cmd_for_error()

        self.startId_cmd = self.__build_fping_startid_command()
        self.endId_cmd = self.__build_fping_endid_command()

    def __check_input_cmd_for_error(self):
        if len(self.cmd['startIds']) > 1:
            raise Exception('more the one startId defined Fping traffic: {}'.format(self.cmd['startIds']))

        if len(self.cmd['endIds']) > 1:
            raise Exception('more the one endId defined Fping traffic: {}'.format(self.cmd['endIds']))

    def __build_fping_startid_command(self):
        return self.__build_fping_command(self.cmd['endIds'][0])

    def __build_fping_endid_command(self):
        return self.__build_fping_command(self.cmd['startIds'][0])

    def __build_fping_command(self, remotenode):
        fping_cmd = 'fping'
        if super().cmd_has_entry('tos'):
            fping_cmd += ' -O {}'.format(self.cmd['tos'])
        if super().cmd_has_entry('rate'):
            fping_cmd += ' -b {}'.format(min(self.cmd['rate']/8, 65488))  # max supported rate = 65488
        if super().cmd_has_entry('ttl'):
            fping_cmd += ' -H {}'.format(self.cmd['ttl'])
        fping_cmd += ' -s -l {}'.format(self.operational_ip_address_lookup[remotenode])
        return fping_cmd

    def get_command_for_node(self, node):
        if node in self.cmd['startIds']:
            return self.startId_cmd
        if node in self.cmd['endIds']:
            return self.endId_cmd

    def get_logfile_for_node(self, node):
        return 'fpinglog_{}.log'.format(self.cmd['flowId'])

    def get_name_for_node(self, node):
        return 'fping'


# =============================================================================
# Define iperf Class
# =============================================================================
class Iperf2(TrafficGeneratorTool):
    def __init__(self, cmd: pandas.DataFrame, operational_ip_address_lookup: dict, debug=True):
        super(Iperf2, self).__init__(cmd, operational_ip_address_lookup, debug)
        self.multicast_Traffic = self.__check_if_multicast_Traffic()
        self.__check_input_cmd_for_error()

        self.startId_cmd = self.iperf_clinet_cmd = self.__build_iperf2_client_command()
        self.endId_cmd = self.iperf_server_cmd = self.__build_iperf2_server_command()

        self.iperf_client_logfile = self.__build_iperf2_client_logfile()
        self.iperf_server_logfile = self.__build_iperf2_server_logfile()

    def __description(self):
        return 'iperf2'

    def __check_if_multicast_Traffic(self):
        return super().cmd_has_entry('multicast')

    def __check_input_cmd_for_error(self):
        if self.multicast_Traffic:
            if len(self.cmd['startIds']) > 1:
                raise Exception('more the one startId defined multicast traffic: {}'.format(self.cmd['startIds']))
        else:
            if len(self.cmd['endIds']) > 1:
                raise Exception('more the one endId defined unicast traffic: {}'.format(self.cmd['endIds']))

    def __build_iperf2_client_command(self):
        return self.__build_iperf2_command('CLIENT')

    def __build_iperf2_server_command(self):
        return self.__build_iperf2_command('SERVER')

    def __build_iperf2_command(self, operationMode):
        # print('multistcast: {} as entry is {}'.format(self.multicast_Traffic, self.cmd['multicast']))
        iperf_cmd = 'iperf'
        if super().cmd_entry_has_value('transportProtocol', 'udp'):
            iperf_cmd += ' -u'
        if operationMode == 'CLIENT':
            if self.multicast_Traffic:
                iperf_cmd += ' -c {} -i 1 -t 3600'.format(self.cmd['multicast'])
            else:
                iperf_cmd += ' -c {} -i 1 -t 3600'.format(self.operational_ip_address_lookup[self.cmd['endIds'][0]])
            if super().cmd_has_entry('tos'):
                iperf_cmd += ' -S {}'.format(self.cmd['tos'])
            if super().cmd_has_entry('rate'):
                iperf_cmd += ' -b {}'.format(self.cmd['rate'])
            if super().cmd_has_entry('ttl'):
                iperf_cmd += ' -T {}'.format(self.cmd['ttl'])
        else:
            if self.multicast_Traffic:
                iperf_cmd += ' -s -B {} -i 1'.format(self.cmd['multicast'])
            else:
                iperf_cmd += ' -s -i 1'
        if super().cmd_has_entry('port'):
            iperf_cmd += ' -p {}'.format(self.cmd['port'])
        # iperf_cmd += ' --reportstyle C'

        return iperf_cmd

    def __build_iperf2_client_logfile(self):
        return self.__build_iperf2_logfile('CLIENT')

    def __build_iperf2_server_logfile(self):
        return self.__build_iperf2_logfile('SERVER')

    def __build_iperf2_logfile(self, operationMode):
        if operationMode == 'CLIENT':
            logfile = 'iperflog_c_{}.log'.format(self.cmd['flowId'])
        else:
            logfile = 'iperflog_s_{}.log'.format(self.cmd['flowId'])
        return logfile

    def get_command_for_node(self, node):
        if node in self.cmd['startIds']:
            return self.iperf_clinet_cmd
        if node in self.cmd['endIds']:
            return self.iperf_server_cmd

    def get_logfile_for_node(self, node):
        if node in self.cmd['startIds']:
            return self.iperf_client_logfile
        if node in self.cmd['endIds']:
            return self.iperf_server_logfile

    def get_name_for_node(self, node):
        if node in self.cmd['startIds']:
            return self.__description() + 'Client'
        if node in self.cmd['endIds']:
            return self.__description() + 'Server'

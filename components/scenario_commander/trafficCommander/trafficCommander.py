#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""
import os
import time
from datetime import datetime
from paramiko import SSHClient
from paramiko import AutoAddPolicy
from scp import SCPClient
from utilities.utils import *
from trafficCommander.nomad.manager import NomadOrchestrator


# =============================================================================
# Define Global Variables
# =============================================================================


# =============================================================================
# Define Traffic Orchestrator Class
# =============================================================================
class TrafficCommander:
    def __init__(self, topologyMgnr, configfile, debug=False, sendCommands=True, collectLogsAtEnd=True):
        self.debug = debug
        self.sendCommands = sendCommands
        self.collectLogsAtEnd = collectLogsAtEnd
        self.topologyMgnr = topologyMgnr
        self.used_nodes = set()
        self.runDate = datetime.now().strftime('%Y_%m_%d_%H_%M')
        self.nomadManager = NomadOrchestrator(
            topologyMgnr, '/var/log/traffic_flows', configfile,
            debug=self.debug, sendCommands=sendCommands)

    def sendCmd(self, flow_df):
        for i, cmd in flow_df.iterrows():
            if cmd['type'] == 'trafficStart':
                self.nomadManager.send_start(cmd)
            elif cmd['type'] == 'trafficStop':
                self.nomadManager.send_stop(cmd)
            else:
                print('unsupported type {}'.format(cmd['type']))
                print(cmd)
            self.used_nodes.update((targeted_nodes_in_cmd(cmd)))

    def getState(self, flow_df):
        pass

    def collectLogs(self):
        print('Collecting logs ...')
        time.sleep(5)
        for node in self.used_nodes:
            ssh = SSHClient()
            ssh.load_system_host_keys()
            ssh.set_missing_host_key_policy(AutoAddPolicy())
            try:
                ssh.connect(hostname=self.topologyMgnr.get_mgmt_address_to_node(node),
                            username='user',
                            password='1qazXSW@',
                            look_for_keys=False)

                scp = SCPClient(ssh.get_transport(), sanitize=lambda x: x)
                # the sanitize=lambda x:x allows the use of a wildcard in the following scp.get()
            except:
                print('failed to connect to {} @{}'.format(node, self.topologyMgnr.get_mgmt_address_to_node(node)))
                continue
            # scp.get('/var/log/traffic_flows/', '/tmp/', True)
            # scp.get('/var/log/traffic_flows/*.log', '/tmp/')

            try:
                # scp.get('/var/log/traffic_flows/iperflog_c_1.log', '/tmp/')
                print('   - /tmp/{}/{}'.format(self.runDate, node))
                os.makedirs('/tmp/{}/{}'.format(self.runDate, node))
                scp.get('/var/log/traffic_flows/*', '/tmp/{}/{}'.format(self.runDate, node))
                # ssh.exec_command('rm -f /var/log/traffic_flows/*')  # not working as no permissions to delet files from root
            except:
                print('failed to copy log files')

    def close(self):
        self.nomadManager.close()
        if self.collectLogsAtEnd and self.sendCommands:
            self.collectLogs()

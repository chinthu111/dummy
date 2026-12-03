#!/usr/bin/python3
# -*- coding: utf-8 -*-

import os
import paramiko
import time

# Docker image that runs LL-DLEP on the remote host. Override with the
# SODENS_DLEP_IMAGE environment variable to point at another registry/tag.
DLEP_IMAGE = os.environ.get('SODENS_DLEP_IMAGE', 'sodens/ll-dlep:1.4')


# =============================================================================
# Define Nexem Manager Object
# =============================================================================
class LldlepClient():
    def __init__(self, ip, user, pw, id, DEBUG=False, sendCmds=True):
        self.id = id
        self.debugActive = DEBUG
        self.sendCommands = sendCmds
        if self.sendCommands:
            self.__start_client(ip, user, pw)

    def __start_client(self, ip, user, pw):
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.client.connect(ip, username=user, password=pw, port=22)
            channel = self.client.invoke_shell()
            self.stdin = channel.makefile('wb')
            self.stdout = channel.makefile('r')
        except paramiko.ssh_exception.AuthenticationException as e:
            print('\n\nLLDLEP SSH Error: {}'.format(e))
        except paramiko.ssh_exception.NoValidConnectionsError as e:
            print('\n\nLLDLEP SSH Error: {}'.format(e))
        except:
            print('\n\nLLDLEP SSH Error Occured\n\n')
        #
        txt = 'cmd: '
        cmds = ['docker stop dlep',
                'docker rm dlep']
        for cmd in cmds:
            self.send_command(cmd)
            txt += '{}, '.format(cmd)
        txt = txt[:-1]
        txt += '/ execute: '
        cmds = ['docker run -it --name=dlep --net=host --rm {} /bin/bash'.format(DLEP_IMAGE),
                'cd /usr/src/dlep/LL-DLEP-master/',
                'Dlep config-file /usr/local/etc/dlep/ll_dlep_config.xml']
        for cmd in cmds:
            self.execute(cmd, printTxt=False)
            txt += '{}, '.format(cmd)
        txt = txt[:-1]
        if self.debugActive:
            print('LL-DLEP {}: {}'.format(self.id, txt))

    def send_command(self, cmd):
        stdin, stdout, stderr = self.client.exec_command('{}'.format(cmd))
        return stdin

    def execute(self, cmd, printTxt=True):
        if self.debugActive & printTxt:
            print('LL-DLEP {} exec: {}'.format(self.id, cmd))
        if self.sendCommands:
            cmd = cmd.strip('\n')
            self.stdin.write(cmd + '\n')
            finish = "end of stdout buffer..."
            echo_cmd = 'echo {}'.format(finish)
            self.stdin.write(echo_cmd + '\n')
            self.stdin.flush()
            for line in self.stdout:
                if str(line).startswith(finish):
                    break
                elif 'command echo not recognized' in str(line):
                    time.sleep(.2)
                    break
                else:
                    pass

    def close(self):
        if self.sendCommands:
            self.send_command('docker stop dlep')
            self.client.close()
            if self.debugActive:
                print('LL-DLEP {}: docker stop dlep'.format(self.id))
        else:
            if self.debugActive:
                print('LL-DLEP (not sent) {}: docker stop dlep'.format(self.id))


class LldlepManager():
    def __init__(self, nodeIDs, DEBUG=False, sendCmds=True):
        self.lldlepClients = {
            id: LldlepClient('10.255.{}.7'.format(id), 'root', '1qaz2XSW@', id,
                            DEBUG=DEBUG, sendCmds=sendCmds) for id in nodeIDs
        }
        if sendCmds == False:
            print('    - LLDLEP: sendCmds=False')

    def execute_lldlep(self, cmd):
        if str(cmd['startId'])[:-3] in self.lldlepClients.keys():
            id = str(cmd['startId'])[:-3]
            cmdLLDLEP = assemble_command(cmd)
            self.lldlepClients[id].execute(cmdLLDLEP)
        # if str(cmd['endId'])[:-3] in self.lldlepClients.keys():
        #     id = str(cmd['endId'])[:-3]
        #     cmdLLDLEP = assemble_parallel_command(cmd)
        #     self.lldlepClients[id].execute(cmdLLDLEP)

    def execute(self, cmd):
        self.execute_lldlep(cmd)
        if cmd['type'] == 'linkUp':
            c = cmd.copy()
            c['type'] = 'linkUp2'
            self.execute_lldlep(c)

    def close(self):
        for client in self.lldlepClients.values():
            client.close()

    def connect_to_fr(self, connection, nodeId, endId, nodeList, NODE_LLDLEP_Endpoints):
        cmds = connect_to_fr_cmds(connection, endId, nodeList)
        for cmd in cmds:
            self.lldlepClients[str(nodeId)[:-3]].execute(cmd)
        for node in nodeList:
            if str(node)[:-3] in self.lldlepClients.keys():
                rEndId = NODE_LLDLEP_Endpoints[int(str(node)[:-3])]
                cmd = reverse_connect_to_fr(connection, rEndId, nodeId)
                self.lldlepClients[str(node)[:-3]].execute(cmd)

    def link_down_inter(self, connection, nodeId, endId, nodeList, NODE_LLDLEP_Endpoints):
        cmds = link_down_inter(connection, endId)
        for cmd in cmds:
            self.lldlepClients[str(nodeId)[:-3]].execute(cmd)
        for node in nodeList:
            if str(node)[:-3] in self.lldlepClients.keys():
                rEndId = NODE_LLDLEP_Endpoints[int(str(node)[:-3])]
                cmd = reverse_connect_to_fr(connection, rEndId, nodeId)
                self.lldlepClients[str(node)[:-3]].execute(cmd)


def assemble_command(cmd):
    if cmd is None:
        return None
    requestTypeDict = {'linkUp': 'up',
                       'linkDown': 'down',
                       'linkUpdate': 'update',
                       'linkUp2': 'update'}
    if cmd['type'] in requestTypeDict.keys():
        rtype = requestTypeDict[cmd['type']]  # command type
        macId = '52:54:00:01:06:{:02x}'.format(int(str(cmd['endId'])[:-3]))
        cmdLLDLEP = 'dest {} {}'.format(rtype, macId)  # initial command
        if cmd['type'] in ['linkUp']:
            cmdLLDLEP += ' IPv4_Address 1;172.26.{}.1'.format(str(cmd['endId'])[:-3])
        if cmd['type'] in ['linkUp2']:
            cmdLLDLEP += ' IPv4_Attached_Subnet 1;172.16.{}.0;30'.format(str(cmd['endId'])[:-3])
        if cmd['type'] in ['linkUpdate']:
            cmdLLDLEP += ''
        if cmd['type'] in ['linkUp', 'linkUp2', 'linkUpdate']:
            if 'bandwidth' in cmd.keys():
                cmdLLDLEP += ' Current_Data_Rate_Transmit {}'.format(int(cmd['bandwidth']))
                cmdLLDLEP += ' Maximum_Data_Rate_Transmit {}'.format(int(cmd['bandwidth']))
            if 'latency' in cmd.keys():
                cmdLLDLEP += ' Latency {}'.format(int(cmd['latency']))
        return cmdLLDLEP
    else:
        return None


def connect_to_fr_cmds(connection, endId, nodeList):
    if connection:
        t = 1
    else:
        t = 0
    macId = '52:54:00:01:06:{:02x}'.format(endId)
    cmds = []
    for nodeId in nodeList:
        cmdLLDLEP = 'dest update {}'.format(macId)  # initial command
        cmdLLDLEP += ' IPv4_Attached_Subnet {};172.16.{}.0;30'.format(t, str(nodeId)[:-3])
        cmds.append(cmdLLDLEP)
    return cmds


def reverse_connect_to_fr(connection, endId, nodeId):
    if connection:
        t = 1
    else:
        t = 0
    macId = '55:54:00:01:06:{:02x}'.format(endId)
    cmdLLDLEP = 'dest update {}'.format(macId)  # initial command
    cmdLLDLEP += ' IPv4_Attached_Subnet {};172.16.{}.0;30'.format(t, str(nodeId)[:-3])
    return cmdLLDLEP


def link_down_inter(connection, endId):
    if connection:
        t = 1
    else:
        t = 0
    macId = '55:54:00:01:06:{:02x}'.format(endId)
    cmdLLDLEP = 'dest down {}'.format(macId)  # initial command
    return [cmdLLDLEP]


def assemble_parallel_command(cmd):
    cmd_p = cmd.copy()
    cmd_p['startId'] = cmd['endId']
    cmd_p['endId'] = cmd['startId']
    cmdLLDLEP = assemble_command(cmd_p)
    return cmdLLDLEP


# =============================================================================
# Test
# =============================================================================
if __name__ == '__main__':
    lldlepNodeIDs = ['49', '50', '81', '113']
    nodeIDs = ['49']
    mngt = LldlepManager(nodeIDs, DEBUG=True)
    #
    cmd = {'type': 'linkUp', 'bandwidth': 1, 'corruption': 0, 'startId': 49001,
           'endId': 42001, 'networkId': 6}
    mngt.execute(cmd)
    # mngt.execute(49, 'dest update 55:54:00:01:06:29 IPv4_Attached_Subnet 1;172.16.42.0;30')
    # print('Waiting to exit')
    # time.sleep(5)
    cmd = {'type': 'linkDown', 'startId': 49001, 'endId': 42001, 'networkId': 6}
    mngt.execute(cmd)
    # time.sleep(2)
    mngt.close()

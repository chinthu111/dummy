#!/usr/bin/python3
# -*- coding: utf-8 -*-

from typing import List, Union
import argparse
import sys
import time
from multiprocessing import Process
# from getpass import getpass
from colorama import init as color_init
from colorama import Fore as FG
# from colorama import Back as BG
# from colorama import Style
from auditorium_scripts.frontend import FrontendBase
# from auditorium_scripts.install_agent import InstallAgent
from auditorium_scripts.uninstall_agent import UninstallAgent
from auditorium_scripts.frontend import ActionFailedError
from topologyManager.manager import TopologyManager

color_init(autoreset=True)


def read_cmd_arguments(args: Union[list, None] = None) -> argparse.Namespace:
    if args is None:
        args = sys.argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '-t', '--topology', type=str, required=True,
        help='Path to the topology file to load'
    )
    parser.add_argument(
        '-c', '--openbach-controller-ip', type=str,
        help='IP address of the machine running the openbach controller'
    )
    parser.add_argument(
        '--user', type=str, default=None,
        help='Username for SSH connection to all agent machines'
    )

    action_group = parser.add_mutually_exclusive_group()
    action_group.add_argument(
        '-i', '--install', action='store_true', help='Install openbach agents'
    )
    action_group.add_argument(
        '-u', '--uninstall', action='store_true',
        help='Uninstall openbach agents'
    )

    return parser.parse_args(args)


class MyInstallAgent(FrontendBase):
    '''
    Shamelessly copied from auditorium_scripts/install_agent.py in order to
    reimplement parse() function, so that the SSH password for the agents
    is taken from function parameters.
    '''
    def __init__(self):
        super().__init__('OpenBACH – Install Agent')
        self.parser.add_argument(
            'agent_address',
            help='IP address of the agent')
        self.parser.add_argument(
            'collector_address',
            help='IP address of the collector')
        self.parser.add_argument(
            'agent_name',
            help='name of the agent')
        self.parser.add_argument(
            '-u', '--user',
            help='username to connect as on the agent-to-be '
                 'if the SSH key of the controller cannot be used to '
                 'connect to the openbach user on the machine.')
        self.parser.add_argument(
            '-r', '--reattach', '--attach-autonomous-agent',
            action='store_true',
            help='re-attach an existing (autonomous) agent '
                 'instead of performing a full-blown installation.')

    def parse(self, args=None, password=None):
        super().parse(args)
        user = self.args.user
        if user is not None:
            if password is None:
                msg = f'Username \'{user}\' given without password '
                msg += 'to establish SSH connection to agents'
                raise ValueError(msg)
            self.args.password = password

    def execute(self, show_response_content=True):
        agent = self.args.agent_address
        collector = self.args.collector_address
        name = self.args.agent_name
        username = self.args.user
        password = self.args.password

        route = 'agent?reattach' if self.args.reattach else 'agent'

        self.request(
            'POST', route, show_response_content=False,
            address=agent, name=name, username=username,
            password=password, collector_ip=collector)
        return self.wait_for_success(
            'install', show_response_content=show_response_content
        )

    def query_state(self):
        address = self.args.agent_address
        return self.request(
            'GET', 'agent/{}/state/'.format(address),
            show_response_content=False)


class OpenbachAgentHandler:
    def __init__(
            self, controller_ip, openbach_user: str = 'openbach',
            openbach_password: str = 'openbach', ssh_password=None):
        self.controller_ip = controller_ip
        self.openbach_user = openbach_user
        self.openbach_password = openbach_password
        self.ssh_password = ssh_password
        self.openbach_credentials = [
            '--controller', self.controller_ip,
            '--login', self.openbach_user,
            '--password', self.openbach_password
        ]

    def install_agent(
            self, agent_ip: str, agent_name: str,
            collector_ip: str = '', user: str = '', reattach: bool = False):
        if not collector_ip:
            collector_ip = self.controller_ip
        req_args = [agent_ip, collector_ip, agent_name]
        if user:
            req_args += ['--user', user]
        if reattach:
            req_args += ['--reattach']
        req_args += self.openbach_credentials
        agent_installer = MyInstallAgent()
        agent_installer.parse(req_args, password=self.ssh_password)
        agent_installer.execute()

    def uninstall_agent(self, agent_ip: str, detach: bool = False):
        req_args = [agent_ip] + self.openbach_credentials
        if detach:
            req_args += ['--detach']
        agent_uninstaller = UninstallAgent()
        agent_uninstaller.parse(req_args)
        res = {}
        try:
            res = agent_uninstaller.execute()
        except ActionFailedError as exc:
            err = res.get('response', {}).get('error', '')
            if err == 'The requested Agent is not in the database':
                msg = f'No openbach agent found at {agent_ip}. Skipping!!!'
                print(FG.YELLOW + msg)
            elif err == '':
                msg = f'Failed to uninstall agent at {agent_ip}. Skipping!!!'
                print(FG.YELLOW + msg)
            else:
                raise exc


def global_time_out_process_join(proc_list: List[Process], timeout: float):
    '''
    Check every 0.1 second the status of all processes from the given process
    list. Once all processes have ended, join() them. After the given timeout,
    if a process is still running, kill (terminate()) and then join() it.
    If the process already ended normally, just join() it.
    '''
    start = time.time()
    while time.time() - start <= timeout:
        if any(proc.is_alive() for proc in proc_list):
            time.sleep(.1)
        else:
            print(FG.GREEN + 'All processes ended normally.')
            for proc in proc_list:
                proc.join()
            break
    else:  # enter here only after the timeout
        for proc in proc_list:
            if proc.is_alive():
                msg = f'Process {proc.name} with ID {proc.pid} is still '
                msg += f'running after timeout({timeout} sec). Killing it ...'
                print(FG.YELLOW + msg)
                proc.terminate()
            else:
                msg = f'Process {proc.name} with ID {proc.pid} ended normally.'
                print(FG.GREEN + msg)
            proc.join()


def main(cmd_args: Union[list, None] = None):
    arguments = read_cmd_arguments(args=cmd_args)
    topo_mgr = TopologyManager(arguments.topology)
    controller_ip = arguments.openbach_controller_ip
    if not controller_ip:
        controller_ip = topo_mgr.get_ip_addr_netsim_controller()

    username = arguments.user
    password = '\n'
    if username:
        prompt_msg = 'Password for SSH connections to all agents: '
        password = input(prompt_msg)

    handler = OpenbachAgentHandler(controller_ip, ssh_password=password)
    tg_nodes = topo_mgr.get_nodes_with_role('Traffic_Generator')
    proc_list = []

    for node in tg_nodes:
        node_name = node['name']
        node_id = int(node['id'])
        agent_name = f'{node_name}_id_{node_id}'
        agent_ip = topo_mgr.get_mgmt_address_to_node(node_id)
        if arguments.install:
            proc = Process(
                target=handler.install_agent, args=(agent_ip, agent_name),
                kwargs={'user': username}
            )
            proc_list.append(proc)
            proc.start()
            msg = f'Installation of openbach agent at IP {agent_ip} started '
            msg += f'on process {proc.name} with ID {proc.pid}. Be patient ...'
            print(FG.GREEN + msg)
            # handler.install_agent(agent_ip, agent_name, user=username)
        elif arguments.uninstall:
            proc = Process(target=handler.uninstall_agent, args=(agent_ip,))
            proc_list.append(proc)
            proc.start()
            msg = f'De-installation of openbach agent at IP {agent_ip} started '
            msg += f'on process {proc.name} with ID {proc.pid}. Be patient ...'
            print(FG.GREEN + msg)
            # handler.uninstall_agent(agent_ip)

    timeout = 480  # 8 minutes: agent De-/installation takes ~4-7 minutes
    global_time_out_process_join(proc_list, timeout)


if __name__ == '__main__':
    main()

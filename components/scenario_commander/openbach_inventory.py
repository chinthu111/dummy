#!/usr/bin/python3
# -*- coding: utf-8 -*-

import argparse
from typing import Union
import os
import sys
import subprocess
from pathlib import Path
# from getpass import getpass
from topologyManager.manager import TopologyManager


def read_cmd_arguments(args: Union[list, None] = None) -> argparse.Namespace:
    if args is None:
        args = sys.argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '-t', '--topology', type=str, required=True,
        help='path to the topology file to load'
    )
    parser.add_argument(
        '-o', '--out-inventory', type=str, default='openbach_inventory',
        help='Name of the openbach inventory file to be generated'
    )
    parser.add_argument(
        '--controller-on-localhost', action='store_true',
        help='Do we want to install openbach controller on the localhost?'
             'Default: False'
    )
    parser.add_argument(
        '--install-agents', type=str, default='all',
        help='Which openbach agents do we want to install? '
             'Choices:\n'
             '   - list of agent IP addresses: AGENT_IP1,AGENT_IP2,AGENT_IP3,...\n'
             '   - none: No agent will be installed'
             '   - all: install the controller and all agents.'
             'Default: all'
    )
    parser.add_argument(
        '--copy-ssh-key', action='store_true',
        help='Do we want to copy public SSH key of the actual machine to the'
             'machines running Openbach agents? Default: False'
    )
    parser.add_argument(
        '--path-to-public-key', type=str,
        help='Path to the file containing the ssh public ID.'
             'Default: ~/.ssh/id_rsa.pub'
    )
    return parser.parse_args(args)


def copy_ssh_key(
        dest_ip_addr: str,
        password: str, login: str = 'user', id_file: Union[str, None] = None):
    def run_process(cmd: list, action: str):
        result = subprocess.run(cmd, check=False)
        if result.returncode != 0:
            print(f"[ERROR]: Couldn't {action}")
            sys.exit(2)

    known_hosts_file = os.path.join(Path().home(), '.ssh', 'known_hosts')
    cmd_line = ['ssh-keyscan', '-H', dest_ip_addr, '>>', known_hosts_file]
    run_process(cmd_line, f'add ID of {dest_ip_addr} to known hosts')

    if id_file is None:
        id_file = os.path.join(str(Path().home()), '.ssh', 'id_rsa.pub')
    cmd_line = [
        'sshpass', '-p', password, 'ssh-copy-id', '-i', id_file,
        f'{login}@{dest_ip_addr}'
    ]
    run_process(cmd_line, f'copy SSH key to {dest_ip_addr}')


def generate_inventory(cmd_args: Union[list, None] = None):
    arguments = read_cmd_arguments(args=cmd_args)
    if arguments.install_agents.strip().lower() == 'all':
        install_hosts = ('controller', 'agents')
    elif arguments.install_agents.strip().lower() == 'none':
        install_hosts = ('controller',)
    else:
        install_hosts = arguments.install_agents.strip().strip(',').split(',')
        install_hosts.append('controller')

    ssh_username = os.getenv('SSH_USER', 'user')
    ssh_password = os.getenv('SSH_PASSWORD', 'FAKE_PASSWORD_CHANGE_ME')
    topo_mgr = TopologyManager(arguments.topology)
    proxy = 'openbach_http_proxy=http://sample-ip:3128/\n'
    proxy += 'openbach_https_proxy=http://sample-ip:3128/\n'

    netsim_ip = topo_mgr.get_ip_addr_netsim_controller()
    inventory = '[controller]\n'

    if 'controller' in install_hosts:
        if arguments.controller_on_localhost:
            inventory += 'localhost ansible_connection=local'
        else:
            inventory += netsim_ip
        inventory += ' openbach_name=Controller\n'
    if arguments.copy_ssh_key:
        copy_ssh_key(
            netsim_ip, ssh_password, login=ssh_username,
            id_file=arguments.path_to_public_key
        )

    inventory += '\n[agent]\n'
    tg_nodes = topo_mgr.get_nodes_with_role('Traffic_Generator')

    for node in tg_nodes:
        node_name = node['name']
        node_id = int(node['id'])
        opb_name = f'{node_name}_id_{node_id}'
        mgmt_ip = topo_mgr.get_mgmt_address_to_node(node_id)
        if 'agents' in install_hosts or mgmt_ip in install_hosts:
            inventory += mgmt_ip + f' openbach_name={opb_name}\n'
        if arguments.copy_ssh_key:
            copy_ssh_key(
                mgmt_ip, ssh_password, login=ssh_username,
                id_file=arguments.path_to_public_key
            )

    inventory += f'\n[all:vars]\n{proxy}'
    inventory += 'install_openbach_extra=yes\n'
    inventory += 'openbach_extra_folder=/tmp/openbach_extra\n'
    default_jobs = '["command_shell", "cpu_monitoring", "fping", '
    default_jobs += '"iperf", "iperf3", "rate_monitoring", "send_logs", '
    default_jobs += '"send_stats", "voip_qoe"]'
    inventory += f'default_jobs={default_jobs}\n'
    inventory += 'openbach_jobs_folders=["/tmp/openbach_extra/'
    inventory += 'externals_jobs/stable_jobs/"]\n'

    git_user = os.getenv('GIT_USER', 'FAKE_USERNAME_CHANGE_ME')
    git_password = os.getenv('GIT_PASSWORD', 'FAKE_PASSWORD_CHANGE_ME')
    inventory += f'ansible_user="{ssh_username}"\n'
    inventory += f'ansible_password="{ssh_password}"\n'
    inventory += f'git_user="{git_user}"\n'
    inventory += f'git_password="{git_password}"\n\n'

    inventory_file_path = os.path.join(os.getcwd(), arguments.out_inventory)
    with open(inventory_file_path, mode='w', encoding='utf-8') as file:
        file.write(inventory)

    install_cmd = 'ansible-playbook -i <PATH_TO_INVENTORY> install.yml '
    install_cmd += '--skip-tags configure_ntp_server '
    install_cmd += '--skip-tags check_resources '  # -u user
    # install_cmd += f'-e \'{{"ansible_password": "{password}"}}\''

    uninstall_cmd = 'ansible-playbook -i <PATH_TO_INVENTORY> uninstall.yml '
    # uninstall_cmd += f'-u user -e \'{{"ansible_password": "{password}"}}\' '
    uninstall_cmd += '-e "{openbach_clear_database: true}"'

    print('[INFO]: Openbach inventory generated to:', inventory_file_path)
    print('\n[INFO]: You can install or uninstall openbach with:')
    print('Change to folder: cd <OPENBACH_FOLDER>/ansible')
    print('\nInstall openbach with:\n', install_cmd)
    print('\nUninstall openbach with:\n', uninstall_cmd)


if __name__ == '__main__':
    generate_inventory()

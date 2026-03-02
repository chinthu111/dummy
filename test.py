cleanup
---
# identify wheter it is a Windows System
- name: check if the target is a Windows System
  set_fact: 
    is_windows: true
  when: ansible_os_family == 'Windows'
  ignore_errors: true

# include install-python when gattering facts failed. 
# gater facts is possible only if python is installed.
- name: Run clean up
  include_role:
    name: python_runtime
  vars:
    state: absent
    os_is_windows: "{{ is_windows | default(False)}}"
  tags:
    - always

---
copy-ssh
---
# identify wheter it is a Windows System
- name: Check if the target is a Windows System
  set_fact: 
    is_windows: true
  when: ansible_os_family == 'Windows'
  ignore_errors: true

- name: "[Linux] Ensure .ssh directory exist on hosts"
  local_action: shell sshpass -p "{{ ansible_ssh_pass }}" ssh {{ ansible_ssh_common_args }} {{ ansible_user }}@{{ ansible_ssh_host }} "mkdir -p ~/.ssh"
  retries: 3
  delay: 3
  register: result
  until: result is not failed
  when: is_windows is not defined

- name: "Linux] Copy pub key to authorized_keys"
  local_action: shell cat ./ssh/ansible.pub | sshpass -p "{{ ansible_ssh_pass }}" ssh {{ ansible_ssh_common_args }} {{ ansible_user }}@{{ ansible_ssh_host }} "cat >> ~/.ssh/authorized_keys"
  retries: 5
  delay: 5
  register: result
  until: result is not failed
  when: is_windows is not defined

- name: "[Winodws] Ensure .ssh directory exist on hosts"
  win_file:
    # for user that not belongs to the administrator group
    # path: C:/Users/{{ ansible_user }}/.ssh
    # for user that belongs to the administrator group
    path: C:/ProgramData/ssh/
    state: directory
  retries: 5
  delay: 5
  register: result
  until: result is not failed
  when: is_windows is defined

- name: "[Winodws] Copy pub key to authorized_keys"
  win_copy:
    src: ./ssh/ansible.pub
    # for user that not belongs to the administrator group
    #dest: C:/Users/{{ ansible_user }}/.ssh/authorized_keys
    # for user that belongs to the administrator group
    dest: C:/ProgramData/ssh/administrators_authorized_keys
  retries: 5
  delay: 5
  register: result
  until: result is not failed
  when: is_windows is defined
  
- name: "[Winodws] Set permission of authorized_keys"
  local_action: shell sshpass -p "{{ ansible_ssh_pass }}" ssh {{ ansible_ssh_common_args }} {{ ansible_user }}@{{ ansible_ssh_host }} 'icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"'
  retries: 5
  delay: 5
  register: result
  until: result is not failed
  when: is_windows is defined


----
distributed ssh 
---
- name: Distribute ssh keys 
  hosts: all
  gather_facts: false
  pre_tasks:
    - setup:
      ignore_errors: true
  tasks:
    - include_tasks: ./copy_ssh_key.yml
    ---------

    dynamic role playbook 

    ---
- name: Ensure ansible prerequisites are met
  hosts: all
  gather_facts: false
  pre_tasks:
    - setup:
      ignore_errors: true
  tasks:
    - include_tasks: ./ensure-prerequisites.yml


- name: Run required roles
  hosts: all
  pre_tasks:
    - include_tasks: ./set-variables.yml
  tasks:
    - include_tasks: ./required-roles.yml
      tags:
        - always
      # Note that it is key that the tag is applied on the task not on the play
      # as tags applied on a play apply to all tasks in the play regardless of
      # whether they're a dynamic import.
      # It is also key that we use include_tasks so that the always tag is not
      # inherited.

- name: Clean Up
  hosts: all
  gather_facts: false
  tasks:
    - include_tasks: ./clean-up.yml
-------------
ensure pre requsit
---
# identify wheter it is a Windows System
- name: check if the target is a Windows System
  set_fact: 
    is_windows: true
  when: ansible_os_family == 'Windows'
  ignore_errors: true

# include python-runtime when gattering facts failed. 
# gater facts is possible only if python is installed.
- name: Run roles to fulfil prerequisites
  include_role:
    name: python_runtime
  vars:
    pullfromremote: False
    state: present
    os_is_windows: "{{ is_windows | default(False)}}"
  when: ansible_facts['python_version'] is not defined 
  tags:
    - always

------------
required role
---
# Iterate over the `role_tags` array of role names and run each one.
- name: Run required roles
  include_tasks: ./run-required-role.yml
  loop: '{{ role_tags }}'
  when: role_tags is defined
  tags:
    - always
----------
run required role

---
- name: 'Run required role: {{ item }}'
  include_role:
    name: '{{ item }}'
------------
set variables
----------
---
# 
- name: Include global vars
  ansible.builtin.include_vars:
    dir: "{{ playbook_dir }}/inputFiles/vars"

# 
- name: Import Variables File
  ansible.builtin.include_vars:
    file: "{{ inputfile }}"
    name: varialbes
  when: inputfile is defined
  with_first_found:
  - files:
      - "{{ inputfile }}"
    skip: true
  register: variable_import

- name:  Find and Map variables from Variables File to Hostvariables 
  set_fact:
    infrastructure: "{{ item.value }}"
  loop: "{{ varialbes.host_variables | dict2items }}"
  loop_control:
    label: "{{ item.value.name }}"
  when: variable_import is not skipped and item.value.name == inventory_hostname


# 
- name: Import topology File as variable
  ansible.builtin.include_vars:
    file: "{{ topologyfile }}"
    name: topology
  when: topologyfile is defined


===================
inventory py

#!/usr/bin/python3


"""


"""


from pprint import pprint


try:
    import json
except ImportError:
    import simplejson as json

try:
    import argparse
except ImportError:
    raise "Failed to import argparse"

try:
    import os.path
except ImportError:
    raise "Failed to import os.path"


# =============================================================================
# Define Global Variables
# ============================================================================
INPUTFILELOCATION = './inputFiles'
TOPOLOGYFILENAME = 'topology.json'
CREDENTIALFILENAME = 'credentials.json'
IFRAVMSFILE = 'infraVMs.json'
IDENTIFIERMGMTINTERFACE = 'mgmt'
ANSIBLESSHPRIVATEYFILE= './ssh/ansible'

# =============================================================================
# Define Utility Functions
# =============================================================================

def read_cli_args():
    global args
    parser = argparse.ArgumentParser()
    parser.add_argument('--list', action = 'store_true')
    parser.add_argument('--host', action = 'store')
    args = parser.parse_args()


def read_json_file(filename):
    filepath = '{}/{}'.format(INPUTFILELOCATION, filename)
    try:
        with open(filepath) as json_file:
            json_dict = json.load(json_file)
        return json_dict
    except IOError as e:
        print("failed open file {}".format(filepath))

def empty_inventory():
    return {'_meta': {'hostvars': {}}}


def trim_netmask_from_ip_address(ip: str) -> str:
    return ip.split("/")[0]

class CrendtialFile():
    def __init__(self, credentials: dict, debug=False):
        """
        In this Class a the name nodeType referce to a vm type machting a specfic template name
        The name nodeType has been to chosen to share a commen naming convention with the topology
        """
        self.credentials = credentials
        self.validate_file()

    def validate_file(self):
        pass

    def add_drefault_credentials(self):
        pass

    def get_nodeTypes(self):
        return self.credentials['nodeTypes']

    def get_credentials_for_nodeType(self, templatename):
        for templateTyp in self.get_nodeTypes():
            if templateTyp['templateName'] == templatename:
                return templateTyp['config']
                

    def add_credentials_to_inventory(self, templatename):
        credentials = self.get_credentials_for_nodeType(templatename)
        if os.path.isfile(ANSIBLESSHPRIVATEYFILE):
            # When the private key is present the paswords for authentication
            # are not added to the variables (ansible_ssh_pass, ansible_password)
            # but instead the location of the private key file 
            connection_vars = {
                "ansible_connection": credentials['connection'],
    #            "ansible_ssh_common_args": "-o StrictHostKeyChecking=no",
                "ansible_ssh_user": credentials['sshUser'],
                "ansible_ssh_pass": credentials['sshPass'],
                "ansible_user": credentials['sshUser'],
                "ansible_become_method": credentials['bocomeMethod'],
                "ansible_become_pass": credentials['becomePass'],
                "ansible_ssh_private_key_file": "./ssh/ansible"
            }
        else:
            connection_vars = {
                "ansible_connection": credentials['connection'],
    #            "ansible_ssh_common_args": "-o StrictHostKeyChecking=no",
                "ansible_ssh_pass": credentials['sshPass'],
                "ansible_password": credentials['sshPass'],
                "ansible_ssh_user": credentials['sshUser'],
                "ansible_user": credentials['sshUser'],
                "ansible_become_method": credentials['bocomeMethod'],
                "ansible_become_pass": credentials['becomePass']
            }
        try:
            connection_vars["ansible_shell_type"] = credentials['shell_type']
        except:
            pass
        return connection_vars


class TopologyNode():
    def __init__(self, topology_node_vars, debug=False):
        self.topology_node_vars = topology_node_vars

    def get_interfaces(self) -> "list[dict]":
        return self.topology_node_vars['interfaces']

    def get_mgmt_interface(self) -> dict:
        for interface in self.get_interfaces():
            if interface['name'] == IDENTIFIERMGMTINTERFACE:
                return interface
        # the fallback strategie is to return the first interface
        return self.get_interfaces()[0]

    def get_mgmt_interface_ip_CIDR(self) -> str:
        return self.get_mgmt_interface()['ipv4Addr']

    def get_mgmt_interfacse_ip(self) -> str:
        return trim_netmask_from_ip_address(self.get_mgmt_interface_ip_CIDR())

    def get_node_name(self) -> str:
        return self.topology_node_vars['name']

    def get_tags(self) -> "list[str]":
        return self.topology_node_vars['config']['tags'] if 'tags' in self.topology_node_vars['config'] else []

    def get_template_name(self) -> str:
        return self.topology_node_vars['config']['templateName']
    
    def add_to_inventory(self, inventory: dict ,credentials: CrendtialFile):
        # add host to inventory
        inventory['hostinventory']['hosts'].append(
            self.get_node_name()
        )
        # add detials (meta data) of node in to the hostvars secetion
        inventory['_meta']['hostvars'][self.get_node_name()] = {
                'ansible_host': self.get_mgmt_interfacse_ip(),
                'ansible_ssh_host': self.get_mgmt_interfacse_ip(),
            }
        try:
            inventory['_meta']['hostvars'][self.get_node_name()].update({
                'role_tags': self.get_tags()
            })
        except:
            #print("no tags defind for".format(self.get_node_name()))
            pass
        self.add_credentials(inventory, credentials)

    def add_credentials(self, inventory: dict, credentials: CrendtialFile):
        try:
            inventory['_meta']['hostvars'][self.get_node_name()].update(
                credentials.add_credentials_to_inventory(self.get_template_name()))
        except:
            #print("failed to find matching template".format(self.get_template_name()))
            pass
        

class TopologyFile():
    def __init__(self, topology: dict, debug=False):
        self.debug = debug
        self.topology = topology
        self.validate_topology()


    def validate_topology(self):
        pass

    def extract_nodes(self):
        return self.topology['nodes']
    
    def get_topology_nodes(self) -> "list[TopologyNode]":
        topology_nodes = []
        for node in self.extract_nodes():
            topology_nodes.append(TopologyNode(node))
        return topology_nodes

class InfraVmsFile():
    def __init__(self, infravms: dict, debug=False):
        self.infravms = infravms['infra_vms']
    
    def check_for_role(self, vm, string):
        return string in vm['roles']

    def get_config_for_role(self, vm, string):
        return vm['config']['ssh_proxy']

    def get_outside_ip(self, vm):
        return vm['outside_ip']

    def add_ssh_proxy(self, inventory: dict):
        ansible_ssh_common_args = '-o ControlMaster=auto -o ControlPersist=60s -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'
        for vm in self.infravms:
            if self.check_for_role(vm, "ssh_proxy"):
                sshproxyconfig = self.get_config_for_role(vm, "ssh_proxy")
                sshproxyip = self.get_outside_ip(vm)
                proxy_arg = ' -o ProxyCommand="ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ' + str(sshproxyconfig['ssh_port']) + ' -W %h:%p -q ' + str(sshproxyconfig['ssh_user']) + '@' + str(sshproxyip) + ' -i ' + str(sshproxyconfig['ssh_key_file']) + '"'
                ansible_ssh_common_args = ansible_ssh_common_args + proxy_arg
            break
        inventory['hostinventory']['vars'].update({
            'ansible_ssh_common_args': ansible_ssh_common_args
        })


class Inventory():
    def __init__(self,topology: TopologyFile, credentials: CrendtialFile, infravms: InfraVmsFile, debug=False):
        self.debug = debug
        self.topology =topology
        self.credentials = credentials
        self.infravms = infravms
        self.inventory = {
            'hostinventory': {
                'hosts': [],
                'vars': {}
            },
            '_meta': {
                'hostvars': {}
            }
        }

        self.add_defaults()

    def add_defaults(self):
        connectiondefaults = {
                    'ansible_connection': 'ssh',
                    'ansible_ssh_user': 'ansible',
                    'ansible_ssh_pass': 'ansible',
                    'ansible_become_method': 'sudo',
                    'ansible_become_pass': 'ansible'
                }
        self.inventory['hostinventory']['vars'].update(connectiondefaults)
        self.infravms.add_ssh_proxy(self.inventory)
    
    def build_inventory(self):
        for node in self.topology.get_topology_nodes():

            if len(node.get_tags()) > 0:   
                node.add_to_inventory(self.inventory, self.credentials)

        return self.inventory



if __name__ == "__main__":
    global args
    inventory = {}
    read_cli_args()
    rawtopologyfile = read_json_file(TOPOLOGYFILENAME)
    topologyfile = TopologyFile(rawtopologyfile)
    rawcrendentialfile = read_json_file(CREDENTIALFILENAME)
    credentialfile = CrendtialFile(rawcrendentialfile)
    rawinfravmsfile = read_json_file(IFRAVMSFILE)
    infravmsfile = InfraVmsFile(rawinfravmsfile)

    inventory = Inventory(topologyfile, credentialfile, infravmsfile)


    # Called with `--list`.
    if args.list:
        ansibleinventory = inventory.build_inventory()
    # Called with `--host [hostname]`.
    elif args.host:
        # Not implemented, since we return _meta info `--list`.
        invenansibleinventorytory = empty_inventory()
    # If no groups or vars are present, return an empty inventory.
    else:
        ansibleinventory = empty_inventory()

    print(json.dumps(ansibleinventory))

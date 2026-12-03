'''Simulation Runner Base'''

from abc import ABC, abstractmethod
from contextlib import contextmanager
import copy
import enum
import itertools
from threading import Lock
from runner.link import Link
from runner.netsim_link import NetSimLink
from runner.node import Node
from runner.plexos import Plexos
from runner.state import State, SimulationState


def _extractIpAddress(ipAddressPlusSlash):
    '''The ip address in the config are defined with their subnet
        i.e. xxx.xxx.0.1/24. This function removes the subnet and
        return just the ip address'''
    return ipAddressPlusSlash.split('/')[0]


@contextmanager
def acquireTimeout(lock, timeout):
    result = lock.acquire(timeout=timeout)
    yield result

    if result:
        lock.release()


def _findNodeById(nodes, nodeId):
    for node in nodes:
        if node['id'] == nodeId:
            return node

    raise Exception(f'Failed to node, id = {id}')


def _findInterfaceByName(interfaces, name):
    for interface in interfaces:
        if interface['name'] == name:
            return interface

    raise Exception(f'Failed to find interface = {name}')


def _isNodeConnectedToNetwork(node, networkId):
    for interface in node['interfaces']:
        if interface['networkId'] == networkId:
            return True

    return False


def _calculateNodesOnNetwork(nodes, networkId):
    result = []

    for node in nodes:
        if _isNodeConnectedToNetwork(node, networkId):
            result.append(node)

    return result


def _findCommonNetworks(interfaceList1, interfaceList2):
    commonNetworks = []

    for interface1 in interfaceList1:
        for interface2 in interfaceList2:
            if interface1['networkId'] == interface2['networkId']:
                commonNetworks.append(interface1['networkId'])

    return commonNetworks


def _calculateConnections(topologyDefinition):
    connections = {}

    nodes = topologyDefinition['nodes']
    networks = topologyDefinition['networks']

    for network in networks:
        if network['type'] == 'netsim_managed':
            nodesOnNetwork = []

            # Only NetSim:Link nodes are connected to netsim_managed networks
            netsimLinks = _calculateNodesOnNetwork(nodes, network['id'])

            # Find the Plexos node attached to the NetSim:Links
            for netsimLink in netsimLinks:
                linkInterfaces = [x for x in netsimLink['interfaces'] if x['networkId'] != network['id']]

                # Find the node attached to this NetSim:Link
                connectedNodeFound = False

                for node in nodes:
                    commonNetworks = _findCommonNetworks(linkInterfaces, node['interfaces'])

                    # Assumption that all nodes have a mgmt interface connected to a common mgmt network. So a
                    # NetSim:Link will have 2 common networks with it's node.
                    if len(commonNetworks) == 2:
                        nodesOnNetwork.append(node['id'])
                        connectedNodeFound = True
                        break

                if not connectedNodeFound:
                    raise Exception(f'Unable to find peer node for NetSim:Link id = {netsimLink["id"]}')

            connections[network['id']] = []

            for connection in list(itertools.permutations(nodesOnNetwork, 2)):
                connections[network['id']].append({
                    'start': connection[0],
                    'end': connection[1]
                })

    return connections


def _updateWithConnections(topologyDefinition):
    topologyDefinition = copy.deepcopy(topologyDefinition)
    connections = _calculateConnections(topologyDefinition)

    for network in topologyDefinition['networks']:
        if network['type'] == 'netsim_managed':
            network['connections'] = connections[network['id']]

    return topologyDefinition


class LinkModificationResult(enum.Enum):
    '''Link Modification Result Enum'''
    SUCCESS = 0
    INVALID_LINK_DETAILS = 1
    LINK_MOD_FAILED = 2
    LINK_NOT_UP = 3
    LINK_ALREADY_UP = 4


def _findModemId(nodes, thisNodeId, networkId):
    for node in nodes:
        if node['id'] != thisNodeId:
            for interface in node['interfaces']:
                if interface['networkId'] == networkId:
                    return node['id']

    raise Exception(f'Failed to find modem id for node {thisNodeId} to network {networkId}')


def _initState(topologyDefinition, toModemInterfaceName='toModem', toNetworkInterfaceName='toNetwork', managementInterfaceName='mgmt'):
    result = State(SimulationState.VALIDATING)

    topologyDefinition = _updateWithConnections(topologyDefinition)

    nodes = topologyDefinition['nodes']

    for node in nodes:
        if node['type'] == 'plexos':
            newNode = Plexos(node['id'], node['name'],
                             _extractIpAddress(_findInterfaceByName(node['interfaces'], managementInterfaceName)['ipv4Addr']))

            # Node can have multiple toModem interfaces
            for interface in node['interfaces']:
                if interface['name'] == toModemInterfaceName:
                    # Find modem ID here.
                    modemId = _findModemId(nodes, node['id'], interface['networkId'])

                    modem = _findNodeById(nodes, modemId)
                    modemNetworkInterface = _findInterfaceByName(modem['interfaces'], toNetworkInterfaceName)

                    # Use the modems toNetwork id for the interfaces network id as that is used by link(Up,Down,Update).
                    newNode.addInterface(interface['name'], interface['macAddr'], _extractIpAddress(interface['ipv4Addr']),
                                         modemNetworkInterface['networkId'], modemId)

            result.addNode(newNode)
        elif node['type'] == 'netsim_link':
            result.addNode(
                NetSimLink(node['id'], node['name'],
                           _extractIpAddress(_findInterfaceByName(node['interfaces'], managementInterfaceName)['ipv4Addr']),
                           _findInterfaceByName(node['interfaces'], toNetworkInterfaceName)['networkId']))

    for network in topologyDefinition['networks']:
        if network['type'] == 'netsim_managed':
            for connection in network['connections']:
                result.addLink(
                    Link(network['id'], connection['start'], connection['end'], Link.State.UNKNOWN, network['maximumBandwidth'],
                         network['defaults']['bandwidth'], network['defaults']['latency'], network['defaults']['jitter'],
                         network['defaults']['loss'], network['defaults']['corruption'], network['defaults'].get('resources', None),
                         network['defaults'].get('relativeLinkQualityReceive', None), network['defaults'].get('relativeLinkQualityTransmit', None)))

    return result


class SimulationRunnerBase(ABC):
    '''Simulation Runner Base Implementation'''
    def __init__(self, toModemInterfaceName='toModem', toNetworkInterfaceName='toNetwork', managementInterfaceName='mgmt'):
        self.state = State()
        self.lock = Lock()

        self.toModemInterfaceName = toModemInterfaceName
        self.toNetworkInterfaceName = toNetworkInterfaceName
        self.managementInterfaceName = managementInterfaceName

    def start(self, simulationDefinition):
        self.state = _initState(simulationDefinition, self.toModemInterfaceName, self.toNetworkInterfaceName, self.managementInterfaceName)

    def updateSimulationState(self):
        if self.state.state == SimulationState.VALIDATING:
            for node in self.state.nodes.values():
                if isinstance(node, NetSimLink):
                    if node.state != Node.State.ACTIVE:
                        return

            self.state.state = SimulationState.READY

    def setNodeActive(self, nodeId):
        with acquireTimeout(self.lock, 1) as acquired:
            if acquired:
                node = self.state.nodes[nodeId]

                if node.state != Node.State.ACTIVE:
                    node.state = Node.State.ACTIVE
                    self.updateSimulationState()
            else:
                # Workaround for a deadlock that occurs when re-loading a topology.
                pass

    def setNodeInactive(self, nodeId):
        with acquireTimeout(self.lock, 1) as acquired:
            if acquired:
                node = self.state.nodes[nodeId]

                if node.state != Node.State.INACTIVE:
                    node.state = Node.State.INACTIVE
                    self.updateSimulationState()
            else:
                # Workaround for a deadlock that occurs when re-loading a topology.
                pass

    @abstractmethod
    def linkUp(self, networkId, startNodeId, endNodeId, bandwidth, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
               relativeLinkQualityTransmit):
        pass

    @abstractmethod
    def linkUpdate(self, networkId, startNodeId, endNodeId, bandwidth, latency, jitter, loss, corruption, resources,
                   relativeLinkQualityReceive, relativeLinkQualityTransmit):
        pass

    @abstractmethod
    def linkDown(self, networkId, startNodeId, endNodeId):
        pass

    @abstractmethod
    def updateMtu(self, networkId, mtu):
        pass

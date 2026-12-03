'''State Implementation'''

import enum
import json
from runner.link import Link
from runner.node import Node


class SimulationState(str, enum.Enum):
    '''Simulation State Enum'''
    UNLOADED = 'UNLOADED'
    VALIDATING = 'VALIDATING'
    READY = 'READY'
    RUNNING = 'RUNNING'


class State():
    '''State'''
    def __init__(self, simulationState=SimulationState.UNLOADED):
        self.state = simulationState
        self.nodes = {}
        self.links = {}

    @staticmethod
    def toJson(state):
        return json.loads(StateEncoder().encode(state))

    def addNode(self, node):
        if isinstance(node, Node):
            self.nodes[node.id] = node
        else:
            raise Exception(f'Provided node is not of type Node: type is {type(node)}')

    def addLink(self, link):
        if isinstance(link, Link):
            self.links[Link.getLinkId(link)] = link
        else:
            raise Exception(f'Provided link is not of type Link: type is {type(link)}')


class StateEncoder(json.JSONEncoder):
    '''State Encoder'''
    @staticmethod
    def genLinkJson(link):
        result = {
            'networkId': link.networkId,
            'startId': link.startId,
            'endId': link.endId,
            'state': link.state,
            'maximumBandwidth': link.maximumBandwidth,
            'bandwidth': link.currentMetrics.currentDataRateTransmit,
            'latency': link.currentMetrics.latency,
            'jitter': link.currentMetrics.jitter,
            'loss': link.currentMetrics.loss,
            'corruption': link.currentMetrics.corruption,
            'mtu': link.currentMetrics.mtu,
        }

        if link.currentMetrics.resources:
            result['resources'] = link.currentMetrics.resources

        if link.currentMetrics.relativeLinkQualityReceive:
            result['relativeLinkQualityReceive'] = link.currentMetrics.relativeLinkQualityReceive

        if link.currentMetrics.relativeLinkQualityTransmit:
            result['relativeLinkQualityTransmit'] = link.currentMetrics.relativeLinkQualityTransmit

        return result

    def default(self, o):
        if isinstance(o, Link):
            return {k: v
                    for k, v in o.__dict__.items() if v is not None}

        if isinstance(o, Node):
            return o.__dict__

        if isinstance(o, State):
            return {
                'state': o.state,
                'nodes': [{
                    'id': node.id,
                    'state': node.state
                } for node in o.nodes.values()],
                'links': [StateEncoder.genLinkJson(link) for link in o.links.values()]
            }

        return json.JSONEncoder.default(self, o)

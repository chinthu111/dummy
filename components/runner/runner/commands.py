'''Commands Implementation'''

import enum
import json


class CommandType(str, enum.Enum):
    '''Command Type Enum'''
    LINK_DOWN = 'linkDown'
    LINK_UP = 'linkUp'
    LINK_UPDATE = 'linkUpdate'
    UPDATE_MTU = 'updateMtu'


class Commands():
    '''Commands'''
    @staticmethod
    def toJson(commands):
        return CommandEncoder().encode(commands)

    @staticmethod
    def fromJson(jsonData):
        result = []

        for command in jsonData:
            result.append(Command.fromJson(command))

        return result


class Command():
    '''Command'''
    def __init__(self, commandType, networkId, startId, endId):
        self.type = commandType
        self.networkId = networkId
        self.startId = startId
        self.endId = endId

    @staticmethod
    def toJson(command):
        return json.loads(CommandEncoder().encode(command))

    @staticmethod
    def fromJson(jsonData):
        commandType = jsonData['type']

        if commandType == CommandType.LINK_DOWN.value:
            return LinkDownCommand(jsonData['networkId'], jsonData['startId'], jsonData['endId'])

        if commandType == CommandType.LINK_UP.value:
            return LinkUpCommand(jsonData['networkId'], jsonData['startId'], jsonData['endId'], jsonData['bandwidth'], jsonData['latency'],
                                 jsonData['jitter'], jsonData['loss'], jsonData['corruption'], jsonData['resources'],
                                 jsonData['relativeLinkQualityReceive'], jsonData['relativeLinkQualityTransmit'])

        if commandType == CommandType.LINK_UPDATE.value:
            return LinkUpdateCommand(jsonData['networkId'], jsonData['startId'], jsonData['endId'], jsonData.get('bandwidth', None),
                                     jsonData.get('latency', None), jsonData.get('jitter', None), jsonData.get('loss', None),
                                     jsonData.get('corruption', None), jsonData.get('resources', None),
                                     jsonData.get('relativeLinkQualityReceive', None), jsonData.get('relativeLinkQualityTransmit', None))

        raise Exception(f'Unsupported command type: {commandType}')


class LinkDownCommand(Command):
    '''Link Down Command'''
    def __init__(self, networkId, startId, endId):
        super().__init__(CommandType.LINK_DOWN, networkId, startId, endId)


class LinkUpCommand(Command):
    '''Link Up Command'''
    def __init__(self, networkId, startId, endId, bandwidth, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                 relativeLinkQualityTransmit):
        super().__init__(CommandType.LINK_UP, networkId, startId, endId)

        self.bandwidth = bandwidth
        self.latency = latency
        self.jitter = jitter
        self.loss = loss
        self.corruption = corruption
        self.resources = resources
        self.relativeLinkQualityReceive = relativeLinkQualityReceive
        self.relativeLinkQualityTransmit = relativeLinkQualityTransmit


class LinkUpdateCommand(Command):
    '''Link Update Command'''
    def __init__(self, networkId, startId, endId, bandwidth=None, latency=None, jitter=None, loss=None, corruption=None, resources=None,
                 relativeLinkQualityReceive=None, relativeLinkQualityTransmit=None):
        super().__init__(CommandType.LINK_UPDATE, networkId, startId, endId)

        self.bandwidth = bandwidth
        self.latency = latency
        self.jitter = jitter
        self.loss = loss
        self.corruption = corruption
        self.resources = resources
        self.relativeLinkQualityReceive = relativeLinkQualityReceive
        self.relativeLinkQualityTransmit = relativeLinkQualityTransmit


class CommandEncoder(json.JSONEncoder):
    '''Command Encoder'''
    def default(self, o):
        if isinstance(o, LinkUpdateCommand):
            return {k: v
                    for k, v in o.__dict__.items() if v is not None}

        if isinstance(o, Command):
            return o.__dict__

        return json.JSONEncoder.default(self, o)

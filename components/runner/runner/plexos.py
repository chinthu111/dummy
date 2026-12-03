'''Plexos Node'''

from runner.node import Node


class Plexos(Node):
    '''Plexos Implementation'''
    def __init__(self, nodeId, name, mgmtIpAddr, state=Node.State.UNKNOWN, username='mipu', password='mipu'):
        super().__init__(nodeId, name, mgmtIpAddr, state, username, password)
        self.interfaces = {}

    def addInterface(self, name, macAddr, ipv4Addr, networkId, modemId):
        self.interfaces[networkId] = Plexos.Interface(name, macAddr, ipv4Addr, networkId, modemId)

    class Interface():
        '''Interface Implementation'''
        def __init__(self, linkName, macAddr, ipAddr, networkId, modemId):
            super().__init__()

            self.linkName = linkName
            self.macAddr = macAddr
            self.ipAddr = ipAddr
            self.networkId = networkId
            self.modemId = modemId

        def __repr__(self):
            return "%s(%r)" % (self.__class__, self.__dict__)

        def __str__(self):
            return "%s(%r)" % (self.__class__, self.__dict__)

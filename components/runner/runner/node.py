'''Node Implementation'''

import enum


class Node():
    '''Node'''
    class State(str, enum.Enum):
        '''Node State'''
        ACTIVE = 'ACTIVE'
        INACTIVE = 'INACTIVE'
        UNKNOWN = 'UNKNOWN'

    def __init__(self, nodeId, name, mgmtIpAddr, state=State.UNKNOWN, username='mipu', password='mipu'):
        self.id = nodeId
        self.name = name
        self.mgmtIpAddr = mgmtIpAddr
        self.username = username
        self.password = password
        self.state = state

    def setActive(self):
        self.state = Node.State.ACTIVE

    def setInactive(self):
        self.state = Node.State.INACTIVE

    def isInactive(self):
        return self.state == Node.State.ACTIVE

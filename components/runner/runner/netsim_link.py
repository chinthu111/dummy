'''NetSim:Link Node Implementation'''

import requests
from runner.node import Node
from runner.dlep_emulator.dlep_emulator_client import DlepEmulatorClient


class RequestFailed(Exception):
    '''Request Filed Exception'''
    def __init__(self, requestMethod, requestUrl, statusCode, errorMessage):
        super().__init__()

        self.requestMethod = requestMethod
        self.requestUrl = requestUrl
        self.statusCode = statusCode
        self.errorMessage = errorMessage

    def __str__(self):
        return f'DlepEmulatorClient.RequestFailed for {self.requestMethod} to {self.requestUrl}. Reason: {self.statusCode}:{self.errorMessage}'


class NetSimLink(Node):
    '''NetSim:Link Node'''
    def __init__(self, nodeId, name, mgmtIpAddr, networkId, state=Node.State.UNKNOWN, username='root', password='mipu'):
        super().__init__(nodeId, name, mgmtIpAddr, state, username, password)

        self.networkId = networkId
        self.dlepEmulatorClient = DlepEmulatorClient(mgmtIpAddr, '1.5.2')

    def destinationUp(self, remoteMacAddr, localMacAddr, ipv4Addr, currentDataRateReceive, maximumDataRateReceive, currentDataRateTransmit,
                      maximumDataRateTransmit, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                      relativeLinkQualityTransmit):
        try:
            self.dlepEmulatorClient.addDestination(remoteMacAddr, localMacAddr, ipv4Addr, currentDataRateReceive, maximumDataRateReceive, currentDataRateTransmit,
                                                   maximumDataRateTransmit, latency, jitter, loss, corruption, resources,
                                                   relativeLinkQualityReceive, relativeLinkQualityTransmit)
        except requests.exceptions.HTTPError as httpError:
            raise RequestFailed(httpError.response.request.method, httpError.response.request.url, httpError.response.status_code,
                                httpError.response.reason) from httpError

    def destinationDown(self, remoteMacAddr, localMacAddr):
        try:
            self.dlepEmulatorClient.deleteDestination(remoteMacAddr, localMacAddr)
        except requests.exceptions.HTTPError as httpError:
            raise RequestFailed(httpError.response.request.method, httpError.response.request.url, httpError.response.status_code,
                                httpError.response.reason) from httpError

    def destinationUpdate(self, remoteMacAddr, localMacAddr, currentDataRateReceive=None, maximumDataRateReceive=None, currentDataRateTransmit=None,
                          maximumDataRateTransmit=None, latency=None, jitter=None, loss=None, corruption=None, resources=None,
                          relativeLinkQualityReceive=None, relativeLinkQualityTransmit=None):
        try:
            self.dlepEmulatorClient.updateDestination(remoteMacAddr, localMacAddr, currentDataRateReceive, maximumDataRateReceive, currentDataRateTransmit,
                                                      maximumDataRateTransmit, latency, jitter, loss, corruption, resources,
                                                      relativeLinkQualityReceive, relativeLinkQualityTransmit)
        except requests.exceptions.HTTPError as httpError:
            raise RequestFailed(httpError.response.request.method, httpError.response.request.url, httpError.response.status_code,
                                httpError.response.reason) from httpError

    def updateMtu(self, mtu):
        try:
            self.dlepEmulatorClient.updateMtu(mtu)
        except requests.exceptions.HTTPError as httpError:
            raise RequestFailed(httpError.response.request.method, httpError.response.request.url, httpError.response.status_code,
                                httpError.response.reason) from httpError

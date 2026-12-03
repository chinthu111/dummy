''' DLEP Emulator Client Implementation'''

import requests
from runner.dlep_emulator.dlep_emulator_request_generator import getDestinationsUrl, genDestinationData, \
                                                               getRestartUrl, getPeersUrl, getUpdateMtuUrl


class DlepEmulatorClient():
    '''Dlep Emulator Client'''
    def __init__(self, serverIpAddr, apiVersion, port=8080):
        self.serverIpAddr = serverIpAddr
        self.apiVersion = apiVersion
        self.port = port
        self.apiBaseUrl = f'http://{serverIpAddr}:{port}/api/{apiVersion}'

    def restart(self):
        requestUrl = getRestartUrl(self.apiBaseUrl)

        with requests.get(requestUrl, timeout=1) as response:
            response.raise_for_status()

    def getPeers(self):
        requestUrl = getPeersUrl(self.apiBaseUrl)

        with requests.get(requestUrl, timeout=1) as response:
            response.raise_for_status()

            return response.json()

    def getDestinations(self):
        requestUrl = getDestinationsUrl(self.apiBaseUrl)

        with requests.get(requestUrl, timeout=1) as response:
            response.raise_for_status()

            return response.json()

    def addDestination(self, destinationMacAddr, SourceMacAddr, ipv4Addr, currentDataRateReceive, maximumDataRateReceive, currentDataRateTransmit,
                       maximumDataRateTransmit, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                       relativeLinkQualityTransmit):
        requestUrl = getDestinationsUrl(self.apiBaseUrl, destinationMacAddr)
        requestData = genDestinationData(ipv4Addr, SourceMacAddr, currentDataRateTransmit, maximumDataRateTransmit, currentDataRateReceive,
                                        maximumDataRateReceive, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                                        relativeLinkQualityTransmit)

        with requests.post(requestUrl, json=requestData, timeout=1) as response:
            response.raise_for_status()

    def updateDestination(self, destinationMacAddr, SourceMacAddr, currentDataRateReceive, maximumDataRateReceive, currentDataRateTransmit,
                          maximumDataRateTransmit, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                          relativeLinkQualityTransmit):
        requestUrl = getDestinationsUrl(self.apiBaseUrl, destinationMacAddr)
        requestData = genDestinationData(None, SourceMacAddr, currentDataRateTransmit, maximumDataRateTransmit, currentDataRateReceive, maximumDataRateReceive,
                                        latency, jitter, loss, corruption, resources, relativeLinkQualityReceive, relativeLinkQualityTransmit)

        with requests.put(requestUrl, json=requestData, timeout=1) as response:
            response.raise_for_status()

    def deleteDestination(self, destinationMacAddr, SourceMacAddr):
        requestUrl = getDestinationsUrl(self.apiBaseUrl, destinationMacAddr)

        with requests.delete(requestUrl, timeout=1) as response:
            response.raise_for_status()

    def updateMtu(self, mtu):
        requestUrl = getUpdateMtuUrl(self.apiBaseUrl)

        with requests.post(requestUrl, json={'mtu': mtu}, timeout=1) as response:
            response.raise_for_status()

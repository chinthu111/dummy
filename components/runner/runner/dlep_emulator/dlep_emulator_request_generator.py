'''Dlep Emulator Helper Functions'''


def getRestartUrl(apiBaseUrl):
    return f'{apiBaseUrl}/restart'


def getPeersUrl(apiBaseUrl):
    return f'{apiBaseUrl}/peers'


def getUpdateMtuUrl(apiBaseUrl):
    return f'{apiBaseUrl}/mtu'


def getDestinationsUrl(apiBaseUrl, destinationMacAddr=None):
    result = f'{apiBaseUrl}/destinations'

    if destinationMacAddr:
        result += f'/{destinationMacAddr}'
    else:
        result = f'{apiBaseUrl}/get_destinations'

    return result


def genDestinationData(ipv4Addr, sourceMacAddr, currentDataRateTransmit, maximumDataRateTransmit, currentDataRateReceive, maximumDataRateReceive, latency,
                       jitter, loss, corruption, resources, relativeLinkQualityReceive, relativeLinkQualityTransmit):
    data = {}

    if ipv4Addr is not None:
        data['ipv4Addr'] = ipv4Addr

    if sourceMacAddr is not None:
        data['sourceMacAddr'] = sourceMacAddr

    if currentDataRateTransmit is not None:
        data['currentDataRateTransmit'] = currentDataRateTransmit

    if maximumDataRateTransmit is not None:
        data['maximumDataRateTransmit'] = maximumDataRateTransmit

    if currentDataRateReceive is not None:
        data['currentDataRateReceive'] = currentDataRateReceive

    if maximumDataRateReceive is not None:
        data['maximumDataRateReceive'] = maximumDataRateReceive

    if latency is not None:
        data['latency'] = latency

    if jitter is not None:
        data['jitter'] = jitter

    if loss is not None:
        data['loss'] = loss

    if corruption is not None:
        data['corruption'] = corruption

    if resources is not None:
        data['resources'] = resources

    if relativeLinkQualityReceive is not None:
        data['relativeLinkQualityReceive'] = relativeLinkQualityReceive

    if relativeLinkQualityTransmit is not None:
        data['relativeLinkQualityTransmit'] = relativeLinkQualityTransmit

    return data

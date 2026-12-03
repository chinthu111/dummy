'''Link'''

from dataclasses import dataclass
import enum


class Link():
    '''Link Implementation'''
    def __init__(self, networkId, startId, endId, state, maximumBandwidth, bandwidth, latency, jitter, loss, corruption, resources=None,
                 relativeLinkQualityReceive=None, relativeLinkQualityTransmit=None):

        self.networkId = networkId
        self.startId = startId
        self.endId = endId
        self.state = state
        self.maximumBandwidth = maximumBandwidth

        # bandwidth can not be greater than maxBandwidth
        bandwidth = min(bandwidth, maximumBandwidth)

        self.defaultMetrics = Link.Metrics(maximumBandwidth, bandwidth, latency, jitter, loss, corruption, resources,
                                           relativeLinkQualityReceive, relativeLinkQualityTransmit)

        self.currentMetrics = Link.Metrics(maximumBandwidth, bandwidth, latency, jitter, loss, corruption, resources,
                                           relativeLinkQualityReceive, relativeLinkQualityTransmit)

    def updateCurrentMetrics(self, currentDataRateReceive=None, maximumDataRateReceive=None, currentDataRateTransmit=None,
                             maximumDataRateTransmit=None, latency=None, jitter=None, loss=None, corruption=None, resources=None,
                             relativeLinkQualityReceive=None, relativeLinkQualityTransmit=None):
        if currentDataRateTransmit is not None:
            self.currentMetrics.currentDataRateTransmit = currentDataRateTransmit

        if maximumDataRateTransmit is not None:
            self.currentMetrics.maximumDataRateTransmit = maximumDataRateTransmit

        if currentDataRateReceive is not None:
            self.currentMetrics.currentDataRateReceive = currentDataRateReceive

        if maximumDataRateReceive is not None:
            self.currentMetrics.maximumDataRateReceive = maximumDataRateReceive

        if latency is not None:
            self.currentMetrics.latency = latency

        if jitter is not None:
            self.currentMetrics.jitter = jitter

        if loss is not None:
            self.currentMetrics.loss = loss

        if corruption is not None:
            self.currentMetrics.corruption = corruption

        if resources is not None:
            self.currentMetrics.resources = resources

        if relativeLinkQualityReceive is not None:
            self.currentMetrics.relativeLinkQualityReceive = relativeLinkQualityReceive

        if relativeLinkQualityTransmit is not None:
            self.currentMetrics.relativeLinkQualityTransmit = relativeLinkQualityTransmit

    class State(str, enum.Enum):
        '''Link State Enum'''
        UP = 'UP'
        DOWN = 'DOWN'
        UNKNOWN = 'UNKNOWN'

    @dataclass
    class Metrics():
        '''Link Metrics'''
        def __init__(self, maximumBandwidth, bandwidth, latency, jitter, loss, corruption, resources=None, relativeLinkQualityReceive=None,
                     relativeLinkQualityTransmit=None):
            self.currentDataRateReceive = bandwidth
            self.maximumDataRateReceive = maximumBandwidth
            self.currentDataRateTransmit = bandwidth
            self.maximumDataRateTransmit = maximumBandwidth
            self.latency = latency
            self.jitter = jitter
            self.loss = loss
            self.corruption = corruption
            self.mtu = 1500
            self.resources = resources
            self.relativeLinkQualityReceive = relativeLinkQualityReceive
            self.relativeLinkQualityTransmit = relativeLinkQualityTransmit

    @staticmethod
    def getLinkId(link):
        return (link.networkId, link.startId, link.endId)

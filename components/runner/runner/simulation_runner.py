'''Simulation Runner'''

import logging
import traceback
from runner.link import Link
from runner.netsim_link import RequestFailed
from runner.simulation_runner_base import SimulationRunnerBase, LinkModificationResult
from runner.simulation_state_monitor import SimulationStateMonitor


class SimulationRunner(SimulationRunnerBase):
    '''Simulation Runner Implementation'''
    def __init__(self, eventLoop, toModemInterfaceName='toModem', toNetworkInterfaceName='toNetwork', managementInterfaceName='mgmt'):
        super().__init__(toModemInterfaceName, toNetworkInterfaceName, managementInterfaceName)
        self.eventLoop = eventLoop
        self.simulationStateMonitor = None

    def start(self, simulationDefinition):
        if self.simulationStateMonitor:
            self.simulationStateMonitor.stop()
            del self.simulationStateMonitor

        super().start(simulationDefinition)

        self.simulationStateMonitor = SimulationStateMonitor(self.eventLoop, self)

    def linkUp(self, networkId, startNodeId, endNodeId, bandwidth, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
               relativeLinkQualityTransmit):
        try:
            if (networkId, startNodeId, endNodeId) not in self.state.links:
                return LinkModificationResult.INVALID_LINK_DETAILS

            link = self.state.links[(networkId, startNodeId, endNodeId)]

            # bandwidth can not be greater then maxBandwidth
            bandwidth = min(bandwidth, link.maximumBandwidth)

            startModemId = self.state.nodes[startNodeId].interfaces[networkId].modemId
            startModem = self.state.nodes[startModemId]

            endMacAddr = self.state.nodes[endNodeId].interfaces[networkId].macAddr
            endIpv4Addr = self.state.nodes[endNodeId].interfaces[networkId].ipAddr

            startMacAddr = self.state.nodes[startNodeId].interfaces[networkId].macAddr

            # Links can be asymmetric so need to update the far end aswell (CDRR).
            receiveLink = self.state.links[(networkId, endNodeId, startNodeId)]

            startModem.destinationUp(endMacAddr, startMacAddr, endIpv4Addr, receiveLink.currentMetrics.currentDataRateTransmit, receiveLink.maximumBandwidth,
                                     bandwidth, link.maximumBandwidth, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                                     relativeLinkQualityTransmit)

            link.updateCurrentMetrics(receiveLink.currentMetrics.currentDataRateTransmit, receiveLink.maximumBandwidth, bandwidth,
                                      link.maximumBandwidth, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                                      relativeLinkQualityTransmit)
            link.state = Link.State.UP

            if receiveLink.state == Link.State.UP:
                # this line is moved upwards ? startMacAddr = self.state.nodes[startNodeId].interfaces[networkId].macAddr
                endModemId = self.state.nodes[endNodeId].interfaces[networkId].modemId
                endModem = self.state.nodes[endModemId]

                endModem.destinationUpdate(startMacAddr, endMacAddr, currentDataRateReceive=bandwidth, maximumDataRateReceive=link.maximumBandwidth)
            # Update the current metrics even if the link is down, so when the link
            # comes up, it has the correct CDRR.
            receiveLink.updateCurrentMetrics(currentDataRateReceive=bandwidth, maximumDataRateReceive=link.maximumBandwidth)

            return LinkModificationResult.SUCCESS
        except RequestFailed as error:
            traceback.print_exc()
            if error.statusCode == 409:
                return LinkModificationResult.LINK_ALREADY_UP

            return LinkModificationResult.LINK_MOD_FAILED
        except Exception as error:
            print(error)
            return LinkModificationResult.LINK_MOD_FAILED

    def linkUpdate(self, networkId, startNodeId, endNodeId, bandwidth, latency, jitter, loss, corruption, resources,
                   relativeLinkQualityReceive, relativeLinkQualityTransmit):
        try:
            if (networkId, startNodeId, endNodeId) not in self.state.links:
                return LinkModificationResult.INVALID_LINK_DETAILS

            link = self.state.links[(networkId, startNodeId, endNodeId)]

            if bandwidth:
                # bandwidth can not be greater then maxBandwidth
                bandwidth = min(bandwidth, link.maximumBandwidth)

            if link.state != Link.State.UP:
                return LinkModificationResult.LINK_NOT_UP

            startModemId = self.state.nodes[startNodeId].interfaces[networkId].modemId
            startModem = self.state.nodes[startModemId]

            endMacAddr = self.state.nodes[endNodeId].interfaces[networkId].macAddr
            startMacAddr = self.state.nodes[startNodeId].interfaces[networkId].macAddr

            startModem.destinationUpdate(endMacAddr, startMacAddr, None, None, bandwidth, None, latency, jitter, loss, corruption, resources,
                                         relativeLinkQualityReceive, relativeLinkQualityTransmit)

            link.updateCurrentMetrics(None, None, bandwidth, None, latency, jitter, loss, corruption, resources, relativeLinkQualityReceive,
                                      relativeLinkQualityTransmit)

            # Links can be asymmetric so need to update the far end aswell (CDRR).
            if bandwidth is not None:
                receiveLink = self.state.links[(networkId, endNodeId, startNodeId)]

                if receiveLink.state == Link.State.UP:
                    endModemId = self.state.nodes[endNodeId].interfaces[networkId].modemId
                    endModem = self.state.nodes[endModemId]

                    endModem.destinationUpdate(startMacAddr, endMacAddr, currentDataRateReceive=bandwidth)

                # Update the current metrics even if the link is down, so when the link
                # comes up, it has the correct CDRR.
                receiveLink.updateCurrentMetrics(currentDataRateReceive=bandwidth)

            return LinkModificationResult.SUCCESS
        except Exception as error:
            logging.error(f'linkUpdate failed: {error}')
            return LinkModificationResult.LINK_MOD_FAILED

    def linkDown(self, networkId, startNodeId, endNodeId):
        try:
            if (networkId, startNodeId, endNodeId) not in self.state.links:
                return LinkModificationResult.INVALID_LINK_DETAILS

            link = self.state.links[(networkId, startNodeId, endNodeId)]

            if link.state != Link.State.DOWN:
                startModemId = self.state.nodes[startNodeId].interfaces[networkId].modemId
                startModem = self.state.nodes[startModemId]

                endMacAddr = self.state.nodes[endNodeId].interfaces[networkId].macAddr
                startMacAddr = self.state.nodes[startNodeId].interfaces[networkId].macAddr

                startModem.destinationDown(endMacAddr, startMacAddr)

                link.state = Link.State.DOWN

            return LinkModificationResult.SUCCESS
        except Exception as error:
            logging.error(f'linkDown failed: {error}')
            return LinkModificationResult.LINK_MOD_FAILED

    def updateMtu(self, networkId, mtu):
        nodesToUpdate = set()

        for link in self.state.links.values():
            if link.networkId == networkId:
                nodesToUpdate.add(link.startId)
                nodesToUpdate.add(link.endId)

        if nodesToUpdate == set():
            return False

        result = True

        for nodeId in nodesToUpdate:
            try:
                netsimLink = self.state.nodes[self.state.nodes[nodeId].interfaces[networkId].modemId]
                netsimLink.updateMtu(mtu)
            except Exception as error:
                logging.error(f'updateMtu failure: nodeId={netsimLink.id}, error={error}')
                result = False

        return result

'''Simulation State Monitor'''

import asyncio
import threading

# -c1: one echo request, -n: numeric output only, -W1: 1 s reply timeout.
# (The former '-n1' is rejected by iputils ping: "invalid option -- '1'".)
PING_COMMAND = ('/bin/ping', '-c1', '-n', '-W1')


async def _pingtest(node, simulationStateMonitor):
    while simulationStateMonitor.running:
        process = await asyncio.create_subprocess_exec(*PING_COMMAND, node.mgmtIpAddr,
                                                       stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

        stdout, _ = await process.communicate()

        if b'1 packets transmitted, 1 received, 0% packet loss' in stdout:
            simulationStateMonitor.simulationRunner.setNodeActive(node.id)
        else:
            simulationStateMonitor.simulationRunner.setNodeInactive(node.id)

        await asyncio.sleep(1)


async def _startPings(simulationStateMonitor):
    await asyncio.gather(
        *[_pingtest(node, simulationStateMonitor) for node in simulationStateMonitor.simulationRunner.state.nodes.values()])


def _threadFunction(simulationStateMonitor):
    eventloop = simulationStateMonitor.eventloop
    eventloop.run_until_complete(_startPings(simulationStateMonitor))


class SimulationStateMonitor():
    '''Simulation State Monitor'''
    def __init__(self, eventloop, simulationRunner):
        try:
            self.running = True
            self.eventloop = eventloop
            self.simulationRunner = simulationRunner
            self.thread = threading.Thread(target=_threadFunction, daemon=True, args=(self, ))
            self.thread.start()
        except Exception as error:
            print(error)
            self.running = False

    def __del__(self):
        self.stop()

    def stop(self):
        if self.running:
            self.running = False
            self.thread.join()

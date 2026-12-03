'''NetSim:Runner entry point'''

import argparse
import asyncio
from runner.app import app
from runner.simulation_runner import SimulationRunner


def parseArgs():
    parser = argparse.ArgumentParser(description='NetSim:Runner')

    parser.add_argument('-p', '--port', help='Port used for management interface.', type=int, default=5000)

    parser.add_argument('--toModemInterfaceName', help='The name of the toModem interfaces of a Plexos node.', type=str, default='toModem')

    parser.add_argument('--toNetworkInterfaceName', help='The name of the toNetwork interfaces of a NetSim:Link node.', type=str,
                        default='toNetwork')

    parser.add_argument('--managementInterfaceName', help='The name of the management interface of a node.', type=str, default='mgmt')

    return parser.parse_args()


if __name__ == '__main__':
    args = parseArgs()

    # The loop is driven by SimulationStateMonitor's worker thread. On Unix
    # (Python >= 3.8) the default child watcher works from any thread, so no
    # watcher needs to be attached to this loop.
    eventLoop = asyncio.new_event_loop()

    # Using dependency injection of the SimulationRunner object
    # to enable unit testing of API without having to run VM nodes.
    # My python solution is ugly, in C++ I would use templates to
    # inject the dependencies at compile time however not sure best
    # way to do that with python and don't currently have the time to
    # find out, so use this method for now.
    app.simulation = SimulationRunner(eventLoop, args.toModemInterfaceName, args.toNetworkInterfaceName, args.managementInterfaceName)

    app.run('0.0.0.0', args.port)

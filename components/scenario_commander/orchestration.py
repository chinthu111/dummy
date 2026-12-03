#!/usr/bin/python3
# -*- coding: utf-8 -*-

# import os
# import utilities.utils as utils
from topologyManager.manager import TopologyManager
from trafficCommander.openbach_orchestrator import OpenbachOrchestrator


def main():
    topo_file = '/opt/scenariocommander/inputFiles/topology.json'
    topo_mgr = TopologyManager(topo_file, debug=False)
    traffic_run_book = 'trafficScenario1.csv'
    link_file = 'Scenario1_9nodes_1.csv'

    orchestrator = OpenbachOrchestrator(
        topo_mgr, traffic_run_book, link_run_book=link_file
    )
    _ = orchestrator.setup_and_launch_traffic()


if __name__ == '__main__':
    main()

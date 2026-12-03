#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""
import time
import nomad
import copy
from utilities.utils import *
from trafficCommander.trafficGenerators.tools import Iperf2, Fping, Raw


# =============================================================================
# Define Global Variables
# =============================================================================


# =============================================================================
# Define Test Functions
# =============================================================================
def read_job_template(filename):
    return read_json(filename)


def get_generator_tool(cmd, operational_ip_address_lookup, debug):
    if cmd['tool'] == 'iperf2':
        return Iperf2(cmd, operational_ip_address_lookup, debug=debug)
    elif cmd['tool'] == 'fping':
        return Fping(cmd, operational_ip_address_lookup, debug=debug)
    elif cmd['tool'] == 'raw':
        return Raw(cmd, operational_ip_address_lookup, debug=debug)
    else:
        #
        raise Exception("the tool '{}' defined in the cmd from {} to {} with id {}".format(
            cmd['tool'], cmd['startIds'], cmd['endIds'], cmd['flowId']))


# =============================================================================
# Define Nomad Job Class
# =============================================================================
class NomadJob:
    def __init__(self, node_mgmt_address, job, sendCommands=True):
        self.node_mgmt_address = node_mgmt_address
        self.sendCommands = sendCommands
        self.job = job
        self.jobID = job['Job']['ID']
        if self.sendCommands:
            self.nomad_client = nomad.Nomad(host=self.node_mgmt_address, timeout=5)

    def start_job(self):
        if self.sendCommands:
            try:
                msg = self.nomad_client.job.register_job(self.jobID, self.job)
            except nomad.api.exceptions.BaseNomadException:
                print('   ! Traffic Generator {} could not be started @{}'.format(
                    self.jobID, self.node_mgmt_address))

    def get_state(self):
        if self.sendCommands:
            response = self.nomad_client.job.get_job(self.jobID)
            return response['Status']

    def stop_job(self):
        if self.sendCommands:
            self.nomad_client.job.deregister_job(self.jobID, purge=True)


# =============================================================================
# Define Nomad Orchestrator Class
# =============================================================================
class NomadOrchestrator:
    def __init__(self, topologyMgnr, logDirectory, configFilename, debug=False, sendCommands=True):
        self.topologyMgnr = topologyMgnr
        self.logDirectory = logDirectory
        self.debug = debug
        self.sendCommands = sendCommands
        self.activeTrafficFlows = {}
        self.bashTemplate = read_job_template(configFilename)['jobtypes']['bash']
        # self.bashTemplate = read_job_template(configFilename)

        self.job = self.bashTemplate

        if sendCommands == False:
            print('   - Nomad: sendCmds=False')

    def render_batch_job_with_tool_input(self, trafficflowkey, tool_name, tool_command, tool_logfile):
        job = copy.deepcopy(self.bashTemplate)
        try:
            job['Job']['ID'] = job['Job']['Name'] = trafficflowkey
            job['Job']['TaskGroups'][0]['Tasks'][0]['Name'] = tool_name
            job['Job']['TaskGroups'][0]['Tasks'][0]['Config']['args'].extend([tool_command, tool_logfile])
        except:
            raise Exception('Failed to render job template - {}'.format(trafficflowkey))
        return job

    def build_nomad_job(self, trafficflowkey, node, tool):
        tool_command = tool.get_command_for_node(node)
        tool_logfile = '{}/{}'.format(self.logDirectory, tool.get_logfile_for_node(node))
        tool_name = tool.get_name_for_node(node)
        job = self.render_batch_job_with_tool_input(trafficflowkey, tool_name, tool_command, tool_logfile)
        node_mgmt_address = self.topologyMgnr.get_mgmt_address_to_node(node)
        if self.debug:
            print('   - {}@{} - starting {}'.format(node, node_mgmt_address, tool_command))
        return NomadJob(node_mgmt_address, job, sendCommands=self.sendCommands)

    def send_start(self, cmd):
        """ register a new job in nomad and execute it
        update of an existing job uses the same mechanism"""
        trafficFlowKey = create_trafficFlowKey(cmd)
        if trafficFlowKey in self.activeTrafficFlows:
            if self.debug:
                print('Traffic flow with key {} already created'.format(trafficFlowKey))
        else:
            self.activeTrafficFlows[trafficFlowKey] = {
                'nomadJobs': []
            }
            operational_ip_address_lookup = dict(
                map(lambda node: (node, self.topologyMgnr.get_operational_address_to_node(node)), targeted_nodes_in_cmd(cmd)))
            generator_tool = get_generator_tool(cmd, operational_ip_address_lookup, self.debug)

            if self.debug:
                print('Starting traffic flow with key {}'.format(trafficFlowKey))
            for node in targeted_nodes_in_cmd(cmd):
                nomad_job = self.build_nomad_job(trafficFlowKey, node, generator_tool)
                nomad_job.start_job()
                self.activeTrafficFlows[trafficFlowKey]['nomadJobs'].append(nomad_job)

    def __delete_nomad_job(self, trafficFlowKey):
        del self.activeTrafficFlows[trafficFlowKey]

    def __stop_nomad_job(self, trafficFlowKey):
        for job in reversed(self.activeTrafficFlows[trafficFlowKey]['nomadJobs']):
            job.stop_job()
        print('Stopped traffic flow with key {} \n'.format(trafficFlowKey))

    def send_stop(self, cmd):
        """deregister a job, and stops all allocations part of it
        (job not queryable after this)"""
        trafficFlowKey = create_trafficFlowKey(cmd)
        if trafficFlowKey in self.activeTrafficFlows:
            self.__stop_nomad_job(trafficFlowKey)
            self.__delete_nomad_job(trafficFlowKey)

    def get_state(self):
        """reads information about a single job for its specification and status"""
        pass

    def close(self):
        """stop all running jobs"""
        for key in self.activeTrafficFlows.keys():
            self.__stop_nomad_job(key)
        self.activeTrafficFlows = {}

'''Main Flask app'''

import json
import logging
import jsonschema
from flask import Flask, request, make_response, jsonify
from runner.commands import CommandType
from runner.error import Error, ParamMissingError, VersionMismatchError, ValidationFailedError, \
    SimulationNotLoadedError, CommandsValidationFailedError
from runner.response import Status
from runner.simulation_runner_base import LinkModificationResult
from runner.state import State, SimulationState

API_VERSION = 'v1_0'
BASE_URL = f'/api/{API_VERSION}'

SCHEMA_URL = 'https://portal.mipu.co.at/topology/schema-01/schema#'


def _loadJsonFile(jsonFilePath):
    with open(jsonFilePath) as jsonFile:
        return json.load(jsonFile)


class RunnerApp(Flask):
    '''Runner App'''
    def __init__(self):
        super().__init__('Runner')
        self.simulation = None
        self.definitionSchemaPath = '/etc/netsim/definition.schema.json'
        self.commandsSchema = '/etc/netsim/runner/commands.schema.json'
        self.errorSchema = '/etc/netsim/runner/error.schema.json'
        self.responseSchema = '/etc/netsim/runner/response.schema.json'
        self.stateSchema = '/etc/netsim/runner/state.schema.json'
        self.simulationState = SimulationState.UNLOADED

        # Reduce access logging
        logging.getLogger('werkzeug').setLevel(logging.WARNING)


app = RunnerApp()


def _validateAgainstSchema(data, schemaFile):
    jsonschema.validate(instance=data, schema=_loadJsonFile(schemaFile))


@app.errorhandler(Error)
def handleError(error):
    response = make_response(Error.toJson(error), 400)

    return response


@app.route(f'{BASE_URL}/load', methods=['POST'])
def loadFunction():
    with app.simulation.lock:
        try:
            simulationDefinition = request.get_json()

            if not simulationDefinition:
                raise ParamMissingError()

            _validateAgainstSchema(simulationDefinition, app.definitionSchemaPath)

            # Check versions match
            if simulationDefinition['$schema'] != SCHEMA_URL:
                raise VersionMismatchError()

            app.simulation.start(simulationDefinition)

            return make_response(jsonify(success=True), 200)
        except jsonschema.exceptions.ValidationError as error:
            raise ValidationFailedError() from error


@app.route(f'{BASE_URL}/state', methods=['GET'])
def stateFunction():
    with app.simulation.lock:
        return make_response(State.toJson(app.simulation.state), 200)


def _executeLinkDown(command):
    result = app.simulation.linkDown(command['networkId'], command['startId'], command['endId'])
    if result == LinkModificationResult.SUCCESS:
        return Status.SUCCESS

    if result == LinkModificationResult.INVALID_LINK_DETAILS:
        return Status.INVALID_LINK

    if result == LinkModificationResult.LINK_MOD_FAILED:
        return Status.LINK_MODIFICATION_FAILED

    return Status.UNKNOWN_ERROR


def _executeLinkUp(command):
    result = app.simulation.linkUp(command['networkId'], command['startId'], command['endId'], command['bandwidth'], command['latency'],
                                   command['jitter'], command['loss'], command['corruption'], command['resources'],
                                   command['relativeLinkQualityReceive'], command['relativeLinkQualityTransmit'])
    if result == LinkModificationResult.SUCCESS:
        return Status.SUCCESS

    if result == LinkModificationResult.INVALID_LINK_DETAILS:
        return Status.INVALID_LINK

    if result == LinkModificationResult.LINK_MOD_FAILED:
        return Status.LINK_MODIFICATION_FAILED

    if result == LinkModificationResult.LINK_ALREADY_UP:
        return Status.LINK_ALREADY_UP

    return Status.UNKNOWN_ERROR


def _executeLinkUpdate(command):
    result = app.simulation.linkUpdate(command['networkId'], command['startId'], command['endId'], command.get('bandwidth', None),
                                       command.get('latency', None), command.get('jitter', None), command.get('loss', None),
                                       command.get('corruption', None), command.get('resources', None),
                                       command.get('relativeLinkQualityReceive', None), command.get('relativeLinkQualityTransmit', None))
    if result == LinkModificationResult.SUCCESS:
        return Status.SUCCESS

    if result == LinkModificationResult.INVALID_LINK_DETAILS:
        return Status.INVALID_LINK

    if result == LinkModificationResult.LINK_MOD_FAILED:
        return Status.LINK_MODIFICATION_FAILED

    if result == LinkModificationResult.LINK_NOT_UP:
        return Status.LINK_NOT_UP

    return Status.UNKNOWN_ERROR


def _executeMtuUpdate(command):
    if app.simulation.updateMtu(command['networkId'], command['mtu']):
        return Status.SUCCESS

    return Status.UNKNOWN_ERROR


@app.route(f'{BASE_URL}/commands', methods=['POST'])
def commandsFunction():
    with app.simulation.lock:
        try:
            commands = request.get_json()

            if app.simulation.state.state not in (SimulationState.READY, SimulationState.RUNNING):
                raise SimulationNotLoadedError()

            if not commands:
                raise ParamMissingError()

            _validateAgainstSchema(commands, app.commandsSchema)

            results = len(commands) * [Status.COMMAND_NOT_ATTEMPTED]

            for i, command in enumerate(commands):
                commandType = command['type']

                if commandType == CommandType.LINK_DOWN:
                    results[i] = _executeLinkDown(command)
                elif commandType == CommandType.LINK_UP:
                    results[i] = _executeLinkUp(command)
                elif commandType == CommandType.LINK_UPDATE:
                    results[i] = _executeLinkUpdate(command)
                elif commandType == CommandType.UPDATE_MTU:
                    results[i] = _executeMtuUpdate(command)
                else:
                    results[i] = Status.UNKNOWN_COMMAND

            # Something was attempted so make sure we are now in the RUNNING state
            if results.count(Status.COMMAND_NOT_ATTEMPTED) != len(results):
                app.simulation.state.state = SimulationState.RUNNING

            if results.count(Status.SUCCESS) == len(results):
                return make_response(jsonify(results), 200)

            return make_response(jsonify(results), 400)
        except jsonschema.exceptions.ValidationError as error:
            raise CommandsValidationFailedError() from error

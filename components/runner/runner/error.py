'''API Error Implementation '''

import json


class Error(Exception):
    '''Error Base Class'''
    def __init__(self, code, name, description):
        super().__init__()
        self.code = code
        self.name = name
        self.description = description

    @staticmethod
    def toJson(error):
        return json.loads(ErrorEncoder().encode(error))

    @staticmethod
    def fromJson(jsonData):
        return Error(jsonData['code'], jsonData['name'], jsonData['description'])


class ErrorEncoder(json.JSONEncoder):
    '''Error Encoder'''
    def default(self, o):
        if isinstance(o, Error):
            return o.__dict__

        return json.JSONEncoder.default(self, o)


class ParamMissingError(Error):
    '''Missing Parameter Error'''
    def __init__(self):
        super().__init__(1, 'PARAM_MISSING', 'A required parameter was not supplied with the request to this endpoint.')


class VersionMismatchError(Error):
    '''Version Mismatch Error'''
    def __init__(self):
        super().__init__(2, 'VERSION_MISMATCH', ('The version of the supplied topology definition object does not match '
                                               'the version this NetSim:Runner instance is configured to handle.'))


class ValidationFailedError(Error):
    '''Config file validation failed Error'''
    def __init__(self):
        super().__init__(3, 'VALIDATION_FAILED', 'The supplied topology definition object failed schema validation.')


class SimulationNotLoadedError(Error):
    '''Simulation not loaded Error'''
    def __init__(self):
        super().__init__(4, 'SIMULATION_NOT_LOADED', 'Simulation not loaded.')


class CommandsValidationFailedError(Error):
    '''Config file validation failed Error'''
    def __init__(self):
        super().__init__(42, 'VALIDATION_FAILED', 'The supplied commands array failed schema validation.')

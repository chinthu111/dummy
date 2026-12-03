'''Response Implementation'''

import enum
import json


class Status(str, enum.Enum):
    '''Status Enum'''
    SUCCESS = 'SUCCESS'
    COMMAND_NOT_ATTEMPTED = 'COMMAND_NOT_ATTEMPTED'
    LINK_NOT_UP = 'LINK_NOT_UP'
    LINK_MODIFICATION_FAILED = 'LINK_MODIFICATION_FAILED'
    LINK_ALREADY_UP = 'LINK_ALREADY_UP'
    INVALID_LINK = 'INVALID_LINK'
    UNKNOWN_COMMAND = 'UNKNOWN_COMMAND'
    UNKNOWN_ERROR = 'UNKNOWN_ERROR'


class Response():
    '''Response Implementation'''
    def __init__(self, status, message):
        self.status = status
        self.message = message

    @staticmethod
    def toJson(response):
        return json.loads(ResponseEncoder().encode(response))

    @staticmethod
    def fromJson(jsonData):
        return Response(jsonData['status'], jsonData['message'])


class ResponseEncoder(json.JSONEncoder):
    '''Response Encoder'''
    def default(self, o):
        if isinstance(o, Response):
            return o.__dict__

        return json.JSONEncoder.default(self, object)

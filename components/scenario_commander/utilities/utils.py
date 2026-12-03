#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""

import os
import pathlib
import shutil
import json
from typing import List
import traceback as tb
import pandas as pd
import yaml

# =============================================================================
# Define Global Variables
# =============================================================================
INPUT_FILE_PATH = 'inputFiles'

NW_CHARACTERISTICS = [
    {'name': 'bandwidth', 'unit': 'bits/sec', 'fallback': 9986988},
    {'name': 'latency', 'unit': '\u03BCsec', 'fallback': 3400},
    {'name': 'jitter', 'unit': '\u03BCsec', 'fallback': 0},
    {'name': 'loss', 'unit': 'percent[%]', 'fallback': 0},
    {'name': 'corruption', 'unit': 'percent[%]', 'fallback': 0},
    {'name': 'resources', 'unit': 'percent[%]', 'fallback': 100},
    {
        'name': 'relativeLinkQualityReceive', 'abbreviation': 'rel_qty_rcv',
        'unit': 'percent[%]', 'fallback': 100
    },
    {
        'name': 'relativeLinkQualityTransmit', 'abbreviation': 'rel_qty_trm',
        'unit': 'percent[%]', 'fallback': 100
    }
]


# =============================================================================
# Define Utility Functions
# =============================================================================
def get_separation_line() -> str:
    term_width = shutil.get_terminal_size()[0]
    return '=' * term_width


def get_project_root_dir():
    file_path = os.path.abspath(__file__)
    prj_root = str(pathlib.Path(file_path).parents[1])
    return prj_root


def get_input_file_path(file: str) -> str:
    """
    Build file path.
    If only a file name is parsed the default path is the Scenario Commander
    default inputFiles
    """
    filepath = None
    if os.sep in file:
        filepath = file
    else:
        filepath = os.path.join(
            get_project_root_dir(), 'inputFiles', file
        )
    return filepath


def read_json(file: str):
    """
    Read a Json file.
    If only a file name is parsed the default path is the Scenario Commander
    default inputFiles
    """
    filepath = get_input_file_path(file)
    try:
        with open(filepath) as json_file:
            json_dict = json.load(json_file)
        return json_dict
    except Exception as exc:
        exc_msg = f'failed to open file {filepath}\n'
        exc_msg += tb.format_exc() + '\n' + str(exc)
        raise exc.__class__(exc_msg)


def read_yaml(file: str):
    """
    Read a Yaml file.
    If only a file name is parsed the default path is the Scenario Commander
    default inputFiles
    """
    filepath = get_input_file_path(file)
    try:
        with open(filepath, 'r') as file_stream:
            yml_dict = yaml.safe_load(file_stream)
        return yml_dict
    except Exception as exc:
        exc_msg = f'failed to open file {filepath}\n'
        exc_msg += tb.format_exc() + '\n' + str(exc)
        raise exc.__class__(exc_msg)


# TODO @godel: implement a unit test for this function
def read_run_book(filename, t_start=0):
    df = pd.DataFrame()
    filepath = get_input_file_path(filename)

    with open(filepath, 'r') as file:
        # TODO @Christian_Dr: The run books have .csv in filename, but their
        #                    content is not really csv.
        # csv_reader = csv.reader(file, delimiter=';')
        # for row in csv_reader:
        for row in file:
            dict_list = row[:-1].split('{')
            dict_list = ['{' + d for d in dict_list]
            dict_list = dict_list[1:]
            dict_list = [eval(d) for d in dict_list]
            df_row = pd.DataFrame(dict_list)
            df = pd.concat([df, df_row], ignore_index=True)

    # TODO: these commented lines apply a map to data frame and revert it again
    # df['type'] = df['type'].map(cmd_ty_dict_r)
    # df = df.sort_values(['timestamp', 'type'])
    # df['type'] = df['type'].map(CMD_TYPE_DICT)
    df = set_col_as_int(df)
    df = df[df['timestamp'] > t_start]
    return df


def get_run_book_cmds(run_book_file: str) -> List[dict]:
    all_run_book_cmds = []
    filepath = get_input_file_path(run_book_file)
    with open(filepath, 'r') as file:
        for line in file:
            dict_list = line[:-1].split('{')
            dict_list = ['{' + cmd for cmd in dict_list]
            dict_list = dict_list[1:]
            dict_list = [eval(cmd) for cmd in dict_list]
            all_run_book_cmds += dict_list
    return all_run_book_cmds


def set_col_as_int(df):
    keys = (
        'startId', 'endId', 'networkId', 'bandwidth',
        'latency', 'flowId', 'rate', 'mtu', 'ttl', 'port'
    )
    for k in keys:
        if k in df.keys():
            df[k] = df[k].astype('Int64')
    return df


def set_col_as_int_2(df):
    for k in ['flowId', 'rate', 'mtu', 'ttl', 'port']:
        if k in df.keys():
            df[k] = df[k].astype('Int64')
    return df


def create_LinkKey(df):
    return '{}-{}-{}'.format(
        int(df['startId']), int(df['endId']), int(df['networkId'])
    )


def render_trafficFlowKey(startIds, endIds, flowId):
    key = '{}-{}->{}'.format(flowId, startIds, endIds)
    key = key.replace(' ', '')
    key = key.replace('[', '')
    key = key.replace(']', '')
    return key


def create_trafficFlowKey(df):
    return render_trafficFlowKey(df['startIds'], df['endIds'], df['flowId'])


def trim_netmask_from_IPAddress(ip: str):
    return ip.split('/')[0]


def targeted_nodes_in_cmd(cmd: pd.DataFrame):
    for node in cmd['endIds']:
        yield node
    for node in cmd['startIds']:
        yield node

#!/usr/bin/python3
# -*- coding: utf-8 -*-

# =============================================================================
# Import Packages
# =============================================================================
from typing import Union
import cli.commandLineInterface as cli
from control.runTimeControl import RunAndTimeManager
from topologyManager.manager import TopologyManager
import utilities.utils as utils
import pandas as pd


# =============================================================================
# Define Global Variables
# =============================================================================

SEND_COMMANDS = {
    'nexen': False,  # True -> Send commands to nexen
    'netsim': True,  # True -> Send commands to netsim
    'lldlep': False,  # True -> Send commands to lldlep
    'nomad': False
}

# set the SIM_SPEED variable to adapt the speed with which the
# scenario is executed, e.g. 5.0 = 5 times faster
SIM_SPEED = 1

# set the CONFIG_FILE_SPEED variable to define the dimension of the timestamps
# in the link and traffic run book. Default is 1.0, unit is second
CONFIG_FILE_SPEED = 1.0

RUN_SCENARIO = True

# TODO: this variable seems to be useless. Remove it?
OVERWRITE_SCENARIO = False

# set the DEBUG flag to activate detailed output on STDOUT.
# True -> Print debug output. # This is set via the command line
DEBUG = True

# set the STEP_BY_STEP flag to execute the scenario step by step
# True -> Pauses after every time step in which commands are sent
STEP_BY_STEP = False

# set the PRINT_ALL_TIME flag to receive an continues output on the STDOUT.
# True -> Continues output on STDOUT
PRINT_ALL_TIME = True

# set the INIT_LINKS flag to ensure all links are down before the scenario
# starts. True -> Puts all links to down before running the scenario
INIT_LINKS = True

# set the LOAD_TOPOLOGY to load the topology file into Netsim and before
# the scenario starts. True -> Loads the topology
# This is set via the command line
LOAD_TOPOLOGY = True

# set the ALL_LINKS_DOWN_END flag to bring all links down after
# the scenario has finished. True -> brings all links down at the end
ALL_LINKS_DOWN_END = False

# set the VISUALIZATION flag to turn on the Visualization
# True -> activates the Visualization
# This is set via the command line
VISUALIZATION = True

# set the STATIC_POSITION flag to overwrite the default node positioning
# behavior of the visualization. If this flag is used a dictionary if
# the (x/y) positions per node has to be parsed. True -> a dict with static
# position is used to place the nodes in the visualization
STATIC_POSITION = True

# CMD_TYPE_DICT = {
#     1: 'linkUp', 2: 'linkUpdate', 3: 'linkDown',
#     4: 'trafficStart', 5: 'trafficStop'
# }

# CMD_TYPE_DICT_R = {CMD_TYPE_DICT[k]: k for k in CMD_TYPE_DICT.keys()}


# =============================================================================
# Read Input file Functions
# =============================================================================

# def read_topology(filename):
#     topology = utils.read_json(filename)
#     return topology

# TODO @Christian_Dr: The run books are not really csv files.
#                    Get rid of the CSV reader?
'''
def read_csv(filename, t_start=0):
    cmd_ty_dict_r = {CMD_TYPE_DICT[k]: k for k in CMD_TYPE_DICT.keys()}
    df = pd.DataFrame()
    filepath = utils.get_input_file_path(filename)

    with open(filepath, 'r') as file:
        csv_reader = csv.reader(file, delimiter=';')
        for row in csv_reader:
            for txt in row:
                dict_list = txt.split('{')
                dict_list = ['{' + d for d in dict_list]
                dict_list = dict_list[1:]
                dict_list = [eval(d) for d in dict_list]
                df_row = pd.DataFrame(dict_list)
                df = pd.concat([df, df_row], ignore_index=True)

    df['type'] = df['type'].map(cmd_ty_dict_r)
    df = df.sort_values(['timestamp', 'type'])
    df['type'] = df['type'].map(CMD_TYPE_DICT)
    df = utils.set_col_as_int(df)
    df = df[df['timestamp'] > t_start]
    return df
'''


# TODO: useless function? Or may be its logic is not yet implemented?
def test_for_scenario_link_sequence_error(
        df_link: Union[pd.DataFrame, None] = None):
    '''
    Documenting for a useless function?
    '''
    error = False
    if not error:
        print('- No Sequence Errors Detected')


# =============================================================================
# Main Code
# =============================================================================
if __name__ == '__main__':
    cmd_line_args = cli.read_cmd_line_arguments()
    cli.print_start()

    # TODO: a better design would be to pass filenames for both run books to
    #       directly to RunAndTimeManager __init__() function and thereby to
    #       load the run books inside the RunAndTimeManager and perform
    #       all affiliation checks there. This would make it a bit easier to
    #       define scenarios from the user or top level point of view.

    print('Creation of a topology manager: ....')
    topo_mgr = TopologyManager(
        cmd_line_args.topology, debug=cmd_line_args.quiet
    )

    print('Accessing link run book: ....')
    # TODO: avoid magic numbers, why is t_start=2 here?
    df_link = None
    if cmd_line_args.run_book_link:
        df_link = utils.read_run_book(cmd_line_args.run_book_link, t_start=2)

    test_for_scenario_link_sequence_error(df_link)

    print('Accessing traffic run book: ....')
    # TODO: avoid magic numbers, why is t_start=-1 here?
    df_traffic = None
    if cmd_line_args.run_book_traffic:
        df_traffic = utils.read_run_book(
            cmd_line_args.run_book_traffic, t_start=-1
        )

    rt_mgr = RunAndTimeManager(
        topo_mgr, send_commands=SEND_COMMANDS, debug=cmd_line_args.quiet,
        sim_speed=SIM_SPEED, config_file_speed=CONFIG_FILE_SPEED,
        step_by_step=STEP_BY_STEP, print_all_time=PRINT_ALL_TIME,
        init_load_topology=cmd_line_args.load, init_links_down=INIT_LINKS,
        all_links_down_cmd=ALL_LINKS_DOWN_END,
        visualization=cmd_line_args.graph, static_position=STATIC_POSITION
    )

    rt_mgr.affiliation_quick_check(df_traffic, df_link)

    if OVERWRITE_SCENARIO:  # TODO: useless variable!
        pass

    if RUN_SCENARIO:
        print(utils.get_separation_line())
        input('\nPress [Enter] to start scenario execution .... \n')
        rt_mgr.execute_scenario(df_traffic, df_link)
        input('\nPress [Enter] to close the scenario execution ...\n')
        rt_mgr.close()

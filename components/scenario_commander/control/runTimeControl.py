import typing
import sys
import traceback as tb
import datetime as dt
import time
import pandas as pd
from topologyManager.manager import TopologyManager
from linkCommander.linkCommander import LinkManager
from visualization.networkgraph import NetworkGraph
from trafficCommander.trafficCommander import TrafficCommander
from colorama import init as color_init
from colorama import Fore as FG


color_init(autoreset=True)


def get_sim_seconds(time_start, sim_speed, config_file_speed):
    '''
    TODO: This should contain a proper function description
    '''
    delta_time = dt.datetime.now() - time_start
    return float(delta_time.total_seconds()) * sim_speed / config_file_speed


def print_time(sim_seconds, sim_cmd_time_steps, config_file_speed):
    '''
    TODO: This should contain a proper function description
    '''
    sim_time = sim_seconds * config_file_speed
    quot, rem = divmod(sim_time, 60)
    next_t_cmd = [
        cmd_time * config_file_speed
        for cmd_time in sim_cmd_time_steps if cmd_time > sim_seconds
    ]
    if next_t_cmd:
        next_quot, next_rem = divmod(next_t_cmd[0], 60)
        next_cmd_txt = f'(Next cmd at {next_quot:02.0f}:{next_rem:02.0f})'
    else:
        next_cmd_txt = '(No more cmds)'
    print(f'\nSimulation time step: {quot:02.0f}:{rem:02.0f} {next_cmd_txt}')


class RunAndTimeManager():
    '''
    TODO: This should contain a class description
    '''
    def __init__(self, topo_mgr: TopologyManager, **kwargs):
        known_init_params = (
            'debug', 'send_commands', 'sim_speed', 'config_file_speed',
            'step_by_step', 'print_all_time', 'init_load_topology',
            'init_links_down', 'all_links_down_cmd', 'visualization',
            'static_position'
        )
        for input_param in kwargs:
            if input_param not in known_init_params:
                exc_msg = 'Unknown init parameter for creation '
                exc_msg += f'of RunAndTimeManager: {input_param}'
                raise KeyError(exc_msg)

        self.debug: bool = kwargs.get('debug', False)

        print('Processing Topology ....')
        self.topology_mgr = topo_mgr

        self.send_commands: typing.Dict[str, bool] = kwargs.get(
            'send_commands',
            {'mcsn': False, 'netsim': False, 'lldlep': False, 'nomad': False}
        )
        self.sim_speed: float = kwargs.get('sim_speed', 1.0)
        self.config_file_speed: float = kwargs.get('config_file_speed', 1.0)
        self.step_by_step: bool = kwargs.get('step_by_step', False)
        self.print_all_time: bool = kwargs.get('print_all_time', True)
        self.init_load_topology: bool = kwargs.get('init_load_topology', False)
        self.init_links_down: bool = kwargs.get('init_links_down', True)
        self.all_links_down_cmd: bool = kwargs.get('all_links_down_cmd', True)
        self.visualization: bool = kwargs.get('visualization', True)
        self.static_position: bool = kwargs.get('static_position', True)

        try:
            print('Initializing link manager ....')
            self.link_mgr = LinkManager(
                self.topology_mgr, debug=self.debug,
                send_commands=self.send_commands,
                init_links_down=self.init_links_down,
                init_load_topology=self.init_load_topology,
                # LinkManager's keyword is 'all_links_down_end'
                all_links_down_end=self.all_links_down_cmd
            )
            print('Initializing traffic manager ....')
            self.traffic_mgr = TrafficCommander(
                self.topology_mgr, 'nomad_job_template.json',
                debug=self.debug, sendCommands=self.send_commands['nomad']
            )
        except KeyboardInterrupt:
            try:
                self.link_mgr.close()
                self.traffic_mgr.close()
            except Exception as exc:
                msg = '[WARNING]: Putting all links down and/or stopping '
                msg += 'the traffic before aborting failed\n'
                msg += tb.format_exc() + '\n' + str(exc)
                raise exc.__class__(msg)
            print('Exit on user request')
            sys.exit(1)
        # TODO: What to do if a different kind of exception occurs?

        if self.visualization:
            try:
                print('Initializing visualization ....')
                self.netGraph = NetworkGraph(
                    self.topology_mgr.get_point_to_point_link(),
                    debug=self.debug, staticPosition=self.static_position
                )
            except Exception as exc:
                msg = '[ERROR]: Failed to initialize visualization object\n'
                msg += tb.format_exc() + '\n' + str(exc)
                raise exc.__class__(msg)

    # TODO: a better class design would be to pass run books for links
    #       and traffic as as parameter to the __init__() method and then to
    #       declare run books as class attributes. By this, the affiliation
    #       check can then be performed inside the __init__() method
    def affiliation_quick_check(
            self, run_book_traffic: typing.Union[pd.DataFrame, None] = None,
            run_book_link: typing.Union[pd.DataFrame, None] = None):
        '''
        Checks if all node and network IDs given in run books are also
        available in the topology
        '''
        print('Affiliation quick check ...')
        print('    - collecting ids from link run book ...')
        raw_link_start_ids = []
        raw_link_end_ids = []
        raw_link_network_ids = []
        if isinstance(run_book_link, pd.DataFrame):
            raw_link_start_ids = run_book_link['startId'].tolist()
            raw_link_end_ids = run_book_link['endId'].tolist()
            raw_link_network_ids = run_book_link['networkId'].tolist()

        print('    - collecting ids from traffic run book ...')
        raw_traffic_start_ids = []
        raw_traffic_end_ids = []
        if isinstance(run_book_traffic, pd.DataFrame):
            raw_traffic_start_ids = run_book_traffic['startIds'].tolist()
            raw_traffic_end_ids = run_book_traffic['endIds'].tolist()

        print('    - checking if extracted IDs are available in topology ...')
        node_id_set = set()
        node_id_set.update(raw_link_start_ids)
        node_id_set.update(raw_link_end_ids)
        # TODO: updating the set a 2nd time with the same content is redundant
        for start_id in raw_traffic_start_ids:
            node_id_set.update(start_id)
        for end_id in raw_traffic_end_ids:
            node_id_set.update(end_id)

        missing_nodes = []
        all_topology_nodes_id = self.topology_mgr.get_full_node_id_list()
        for node_id in node_id_set:
            # TODO: The following if-block is always evaluated to false
            #       The code in this if-block is therefore a dead code
            # if pd.isna(node_id):
            #     exc_msg = 'Error in IDs defined in run book: the extracted '
            #     exc_msg += f'node id set is {node_id_set}'
            #     raise Exception(exc_msg)
            if node_id not in all_topology_nodes_id:
                missing_nodes.append(node_id)

        net_id_set = set()
        net_id_set.update(raw_link_network_ids)
        missing_networks = []
        all_topology_networks_id = self.topology_mgr.get_network_id_list()
        for net_id in net_id_set:
            if net_id not in all_topology_networks_id:
                missing_networks.append(net_id)

        if len(missing_networks) > 0:
            exc_msg = 'Following network(s) found in the run books is/are '
            exc_msg += f'not defined in the topology: {missing_networks}'
            raise Exception(exc_msg)
        if len(missing_nodes) > 0:
            exc_msg = 'Following node(s) found in the run books is/are '
            exc_msg += f'not defined in the topology: {missing_nodes}'
            raise Exception(exc_msg)
        print('    - Affiliation check PASSED')

    def execute_scenario(
            self, run_book_traffic: typing.Union[pd.DataFrame, None] = None,
            run_book_link: typing.Union[pd.DataFrame, None] = None):
        '''
        Main function that executes the simulation scenario
        '''
        if run_book_traffic is None and run_book_link is None:
            msg = '[Warning]: Neither a run book for traffic nor for links are '
            msg += 'given. Nothing to do, exiting the simulation...'
            print(FG.YELLOW + msg)
            return

        run_book_link_given = isinstance(run_book_link, pd.DataFrame)
        run_book_traffic_given = isinstance(run_book_traffic, pd.DataFrame)

        run_max = 0
        if run_book_link_given and run_book_traffic_given:
            run_max = max(
                run_book_link['timestamp'].max() + 4,
                run_book_traffic['timestamp'].max() + 4
            )
        elif run_book_traffic_given:
            run_max = run_book_traffic['timestamp'].max() + 4
        elif run_book_link_given:
            run_max = run_book_link['timestamp'].max() + 4

        time_start = dt.datetime.now()
        sim_seconds = -1
        sim_seconds_prev = -1

        sim_cmd_time_steps = []
        if isinstance(run_book_link, pd.DataFrame):
            sim_cmd_time_steps = sorted(run_book_link['timestamp'].unique())
        else:
            msg = '[Warning]: No link run book provided. Putting all links up'
            print(FG.YELLOW + msg)
            self.link_mgr.send_cmd_all_links_up()
            if self.visualization:
                self.netGraph.update_visual_all_links('linkUp')

        try:
            print('Executing scenario .... ')
            while sim_seconds < run_max:
                sim_seconds = get_sim_seconds(
                    time_start, self.sim_speed, self.config_file_speed
                )
                # TODO: do we really want the bitwise comparison operator(&) ?
                df_link_cmd = {}
                if isinstance(run_book_link, pd.DataFrame):
                    df_link_cmd = run_book_link[
                        (run_book_link['timestamp'] > sim_seconds_prev)
                        & (run_book_link['timestamp'] <= sim_seconds)
                    ]
                    self.link_mgr.send_cmds_to_links(df_link_cmd)
                else:
                    msg = '[Warning]: No link run book provided. '
                    msg += 'All links are therefore UP per default !!'
                    print(FG.YELLOW + msg)

                if isinstance(run_book_traffic, pd.DataFrame):
                    df_traffic_cmd = run_book_traffic[
                        (run_book_traffic['timestamp'] > sim_seconds_prev)
                        & (run_book_traffic['timestamp'] <= sim_seconds)
                    ]
                    self.traffic_mgr.sendCmd(df_traffic_cmd)
                else:
                    msg = '[Warning]: No traffic run book provided. '
                    msg += 'traffic generation deactivated !!'
                    print(FG.YELLOW + msg)

                sim_seconds_prev = sim_seconds
                time.sleep(1)  # TODO: why sleeping? Any functional necessity?

                if self.visualization:
                    self.netGraph.update_link_visual(df_link_cmd)
                    self.netGraph.update_traffic_visual(df_link_cmd)
                if len(df_link_cmd) or self.print_all_time:
                    print_time(
                        sim_seconds, sim_cmd_time_steps, self.config_file_speed
                    )
                if self.step_by_step and len(df_link_cmd):
                    t_pause = dt.datetime.now()
                    input('Press [Enter] to continue...\n')
                    pause_seconds = dt.datetime.now() - t_pause
                    time_start += pause_seconds
        except KeyboardInterrupt:
            self.close()
            print('Exit on user request')
            sys.exit(1)

    def close(self):
        '''
        Put all links down and stops the traffic. This method is usually called
        before exiting the simulation.
        '''
        self.link_mgr.close()
        self.traffic_mgr.close()

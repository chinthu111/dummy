import argparse
import sys
from typing import Union
import utilities.utils as utils
import ascii_figures as ascii_fig


def read_cmd_line_arguments(
        args: Union[list, None] = None) -> argparse.Namespace:
    cli_description = """Running a test Scenario.
    A test Scenario includes Link and Traffic Orchestration.

    Note: For all file path: If only a file name is parsed the default path is
    the Scenario Commander default inputFiles.
    """
    if args is None:
        args = sys.argv[1:]

    parser = argparse.ArgumentParser(description=cli_description)
    parser.add_argument(
        '-t', '--topology', type=str, required=True,
        help='path to the topology file to load'
    )
    parser.add_argument(
        '-rt', '--run-book-traffic', type=str,
        help='path to the traffic flow run book file to load',
    )
    parser.add_argument(
        '-rl', '--run-book-link', type=str,
        help='path to link run book file to load. In case no run book '
             'for links is provided, all links are put up for the whole simulation',
    )
    parser.add_argument(
        '-l', '--load', action='store_true',
        help='use this parameter to load the topology'
    )
    parser.add_argument(
        '-c', '--config', type=str,
        help='path to the config file to load (not yet implemented)'
    )
    parser.add_argument(
        '-g', '--graph', action='store_true',
        help='use this parameter to enable netgraph to display changes'
    )
    parser.add_argument(
        '-q', '--quiet', action='store_false',
        help='use this parameter suppress verbose output'
    )

    # TODO: this is redundant, since argparse argparse takes care of this
    if len(sys.argv) == 1:
        parser.print_usage(sys.stderr)
        sys.exit(1)

    return parser.parse_args(args)


def print_start():
    print(ascii_fig.scenario_ctl_fig)
    print(utils.get_separation_line())
    input('\nPress [Enter] to start >>>\n')
    print('Starting ..., \n')
    print(utils.get_separation_line())


# =============================================================================
# Debug Code
# =============================================================================
if __name__ == '__main__':
    cmd_line_args = read_cmd_line_arguments()
    print_start()
    print(cmd_line_args)

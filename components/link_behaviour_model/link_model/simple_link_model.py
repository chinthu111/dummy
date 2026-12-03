#!/usr/bin/python3

"""
Description:
    This script implements the most basic link model, which simply put the
    link between 2 nodes up when their distance to each other is less than a
    defined threshold, and it put the link down otherwise. For a link up, this
    model simply apply nominal link characteristics from the topology file.

    One can define more complex link models to be used in the network simulator.
    This is done by implementing a python script inside the "link_model" folder.
    This module muss implement a function named "compute_link_state(link)" which
    takes a python dict representing a link description as input, and it should
    return the same python dict filled with more information like the link state,
    the link characteristics...etc. The input dict has
    form: {'startId': id1, 'endId': id2, 'networkId': id3}. The output
    dict is the same as input with additional key-value pairs like:
    {'type': 'linkUp', 'bandwidth': 1042, 'latency': 10, ....}

Usage: This python file is meant to be imported in other modules in order
       to use the link behavior model implemented here.

Date creation: May 2024

"""

from math import sqrt
from typing import Union
import tools
import dis_interface as dis
from colorama import Fore as FG
from colorama import init as color_init
color_init(autoreset=True)


def compute_link_state(input_link: dict) -> Union[dict, None]:
    """compute_link_state Given a point to point 'link' defined as python dict,
    this function applies a link model to compute the actual state of the link.
    In this case the simple link model is used, which simply put the link up
    with its nominal characteristics from the topology file when the distance
    between the nodes is less than a threshold, or put the link down otherwise.

    Args:
        input_link (dict): Point to point link as python dict, e.g.
        example: {'startId': 1, 'endId': 2, 'networkId': 1}

    Returns:
        dict: python dict with the new state of the link, e.g 'linkUp' or
              'linkDown' and link characteristics as key value pairs
    """
    if dis.get_status() != 'running':
        msg = '[WARNING]: DIS interface is not running, nothing done.'
        print(FG.YELLOW + msg)
        return None

    conf_thresholds = tools.CONFIG['distance_thresholds']
    nw_id = input_link['networkId']
    threshold = None

    for item in conf_thresholds:
        if item['networkId'] == nw_id:
            threshold = item['threshold']
            break

    assert_msg = FG.RED + f'Distance threshold for network ID {nw_id} not '
    assert_msg += 'defined in config file'
    assert threshold is not None, assert_msg

    start_id = input_link['startId']
    end_id = input_link['endId']

    # Fetching positions of the assets. Velocities and orientations are not
    # necessary in this simple link model
    pos1 = dis.get_position(start_id)
    pos2 = dis.get_position(end_id)
    if pos1 is None or pos2 is None:
        return None

    dist = __compute_distance(pos1, pos2)

    # if tools.LOG_LEVEL == 'debug':
    #     print(f'\nDistance {start_id} --> {end_id}: {dist:.2f}')

    # creating the python dict which will hold new link characteristics
    output_link = {}
    output_link['distance'] = dist
    for key, val in input_link.items():
        output_link[key] = val

    # Applying the simple link model
    if dist < threshold:
        output_link['type'] = 'linkUp'
        for key, val in tools.get_default_characteristics(nw_id).items():
            output_link[key] = val
    else:
        output_link['type'] = 'linkDown'

    return output_link


def __compute_distance(pos1: tuple, pos2: tuple) -> float:
    assert len(pos1) == len(pos2) == 3
    dist_sq = 0.0

    for coord1, coord2 in zip(pos1, pos2):
        dist_sq += (coord1 - coord2)*(coord1 - coord2)

    return sqrt(dist_sq)


if __name__ == '__main__':
    ptp_links = tools.get_point_to_point_links()
    state = compute_link_state(ptp_links[0])
    print(state)

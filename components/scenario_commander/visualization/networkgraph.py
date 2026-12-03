#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug  3 08:50:59 2021

@author: drch150
"""
import networkx as nx
# import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
# import matplotlib.animation as animation
import utilities.utils as utils


# =============================================================================
# Define Global Variables
# =============================================================================
COLOR_SCHEMA = {
    '1': 'blue', '2': 'red', '3': 'orange', '4': 'yellow',
    '5': 'green', '6': 'purple', '7': 'pink'
}

POS_DICT = {
    1: (-2.5, 2.5), 2: (0, 2.5), 3: (2.5, 2.5), 4: (-2.5, 0), 5: (0, 0),
    6: (2.5, 0), 7: (-2.5, -2.5), 8: (0, -2.5), 9: (2.5, -2.5)
}


# =============================================================================
# Define Test Functions
# =============================================================================
def create_arrow_direction(link):
    if link['startId'] < link['endId']:
        return '-|>'
    else:
        return '-|>'


def create_arrow_rad(link):
    if link['startId'] < link['endId']:
        return 1
    else:
        return -1


def create_link_color(link):
    network_id = str(link['networkId'])
    return COLOR_SCHEMA.get(network_id, 'black')


# =============================================================================
# Define Manager
# =============================================================================
class NetworkGraph:
    def __init__(self, max_ptpllist, debug=False, staticPosition=False):
        self.debug = debug
        self.staticPosition = staticPosition
        self.df_link_inventory = pd.DataFrame()
        self.init_link_inventory(max_ptpllist)
        self.MG = nx.from_pandas_edgelist(
            self.df_link_inventory, source='startId', target='endId',
            edge_attr=['linkKey', 'state', 'arrow'],
            create_using=nx.MultiDiGraph()
        )

        if self.staticPosition:
            self.pos = POS_DICT
        else:
            self.pos = nx.circular_layout(self.MG)

        self.draw_nodes_and_labels()

        nx.draw_networkx_nodes(self.MG, self.pos, node_size=800)
        nx.draw_networkx_labels(self.MG, self.pos, font_size=14)

        plt.axis('off')
        plt.pause(0.0001)

    def init_link_inventory(self, max_ptpllist):
        for ptpl in max_ptpllist:
            df_row = pd.DataFrame(ptpl, index=[0])
            self.df_link_inventory = pd.concat(
                [self.df_link_inventory, df_row], ignore_index=True
            )
        self.df_link_inventory = utils.set_col_as_int(self.df_link_inventory)
        self.df_link_inventory['state'] = 'Down'
        self.df_link_inventory['arrow'] = self.df_link_inventory.apply(
            create_arrow_direction, axis=1
        )
        self.df_link_inventory['rad'] = self.df_link_inventory.apply(
            create_arrow_rad, axis=1
        )
        self.df_link_inventory['color'] = self.df_link_inventory.apply(
            create_link_color, axis=1
        )
        self.df_link_inventory['linkKey'] = self.df_link_inventory.apply(
            utils.create_LinkKey, axis=1
        )
        self.df_link_inventory.index = self.df_link_inventory['linkKey']

    def draw_nodes_and_labels(self):
        nx.draw_networkx_nodes(self.MG, self.pos, node_size=800)
        nx.draw_networkx_labels(self.MG, self.pos, font_size=14)

    def draw_links(self, ax):
        for i, link in self.df_link_inventory[self.df_link_inventory['state'] == 'Up'].iterrows():
            arrow_style = f"{link['arrow']}, head_width=3, head_length=20"
            ax.add_patch(
                patches.FancyArrowPatch(
                    posA=self.pos[link['startId']],
                    posB=self.pos[link['endId']],
                    arrowstyle=arrow_style, color=link['color'], alpha=1,
                    connectionstyle=f"arc3,rad={str(0.1*link['networkId'])}",
                )
            )

    # def draw_trafficGenerators(self, ax):
    #     rectangle = plt.Rectangle((0, 0), 1, 1, fc='blue', ec='red')
    #     pts = np.array([[2,2], [6,5], [3,np.sqrt(5**2 - 2**2)]])
    #     tp1 = patches.Polygon([[0,0.2], [0.2, 0.2], [0.1, 0.3]], closed=False)
    #     p2 = patches.Polygon([[0,0], [0.2, 0], [0.2, 0], [0.2, 0.2]], closed=False)
    #     # ax.add_patch(rectangle)
    #     # ax.add_patch(tp1)
    #     ax.add_patch(p2)

    def update_link_inventory(self, updates):
        for i, upd in updates.iterrows():
            if upd['linkKey'] in self.df_link_inventory.index:
                if upd['type'] == 'linkUp':
                    self.df_link_inventory.at[upd['linkKey'], 'state'] = 'Up'
                elif upd['type'] == 'linkDown':
                    self.df_link_inventory.at[upd['linkKey'], 'state'] = 'Down'
            else:
                if self.debug:
                    print('Link with id {} not found in visualisation inventory'.format(upd['linkKey']))

    def update_link_visual(self, updates):
        if len(updates) > 0:
            updates = updates[updates['type'] != 'linkUpdate']
            updates['linkKey'] = updates.apply(utils.create_LinkKey, axis=1)
            if self.debug:
                print('updating visualisation based on Scenario sequence:')
            ax = plt.gca()
            ax.clear()
            self.update_link_inventory(updates)
            self.draw_nodes_and_labels()
            self.draw_links(ax)
            # self.draw_trafficGenerators(ax)
            plt.title('t={}s'.format(updates['timestamp'].max()))
        plt.axis('off')
        plt.pause(0.0001)

    def update_visual_all_links(self, update: str):
        if update == 'linkUp':
            new_state = 'Up'
        else:
            new_state = 'Down'
        for idx in self.df_link_inventory.index:
            self.df_link_inventory.at[idx, 'state'] = new_state
        # print(self.df_link_inventory)
        ax = plt.gca()
        ax.clear()
        self.draw_nodes_and_labels()
        self.draw_links(ax)
        plt.axis('off')
        plt.pause(0.0001)

    def update_traffic_visual(self, updates):
        if len(updates) > 0:
            pass


# =============================================================================
# Test and Debug Code
# =============================================================================
if __name__ == '__main__':
    import matplotlib.patches as patches
    # G=nx.MultiGraph([(1,2),(1,2),(1,2),(3,1),(3,2),(2,1)])
    G = nx.MultiGraph()
    # G.add_edge(1,2, key=1, label=10, arrow='-|>', colour='red')
    # G.add_edge(1,2, key=2, label=20, arrow='-|>', colour='green')
    # G.add_edge(1,2, key=3, label=30, arrow='-|>', colour='blue')
    # G.add_edge(3,1, key=1, label=10, arrow='-|>', colour='red')
    # G.add_edge(3,2, key=1, label=10, arrow='-|>', colour='red')
    # G.add_edge(2,1, key=3, label=30, arrow='<|-', colour='blue')
    G.add_edge(1, 2, label=10, arrow='-|>', colour='red')
    G.add_edge(1, 2, label=20, arrow='-|>', colour='green')
    G.add_edge(1, 2, label=30, arrow='-|>', colour='blue')
    G.add_edge(3, 1, label=10, arrow='-|>', colour='red')
    G.add_edge(3, 2, label=10, arrow='-|>', colour='red')
    G.add_edge(2, 1, label=30, arrow='<|-', colour='blue')
    pos = nx.random_layout(G)
    nx.draw_networkx_nodes(G, pos, node_color='r', node_size=100, alpha=1)
    ax = plt.gca()
    for e in G.edges:
        print(e)
    for e in G.edges(data=True, keys=True):
        print(e)
    nx.draw_networkx_nodes(G, pos, node_size=800)
    nx.draw_networkx_labels(G, pos, font_size=14)
    for e in G.edges(data=True, keys=True):
        # print(e[3]['arrow'])
        # print(e[2])
        # ax.annotate(e[3]['label'],
        #             xy=pos[e[0]], xycoords='data',
        #             xytext=pos[e[1]], textcoords='data',
        #             )
        ax.add_patch(patches.FancyArrowPatch(
            posA=pos[e[0]],
            posB=pos[e[1]],
            arrowstyle='{}, head_width=3, head_length=20'.format(e[3]['arrow']),
            color=e[3]['colour'],
            connectionstyle='arc3,rad=rrr'.replace('rrr', str(0.1*e[2])),
            alpha=1
        ))
    plt.axis('off')
    plt.show()

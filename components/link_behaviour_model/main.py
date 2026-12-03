# Original lines 1-15 are not visible in the supplied pictures.

import time
import tools
import dis_interface as dis
from colorama import Fore as FG
from colorama import init as color_init
color_init(autoreset=True)


# TODO: Using 'exec()' function to import user defined link models is bad.
# TODO: May be there is a better solution?

# ---------------- Import User defined link behavior models ----------------
for conf in tools.LINK_MODEL_DEFINITIONS:
    __NW_ID: int = conf['networkId']
    __MODEL_DEF: str = conf['file']
    assert __MODEL_DEF.isidentifier()
    __TRY_SCRIPT = f'import link_model.{__MODEL_DEF} as model_{__NW_ID}'
    __FALLBACK_SCR = f'import link_model.simple_link_model as model_{__NW_ID}'
    try:
        exec(__TRY_SCRIPT, globals())  # pylint: disable=exec-used
    except ModuleNotFoundError:
        if tools.LOG_LEVEL == 'debug':
            __WARN_MSG = '[WARNING]: Could not import link behavior model for "'
            __WARN_MSG += f'{__MODEL_DEF}". Fall back to the simple link model.'
            print(FG.YELLOW + __WARN_MSG)
        exec(__FALLBACK_SCR, globals())  # pylint: disable=exec-used


def __get_state(link: dict, all_states):
    # With send_netsim_cmd=true, all_states is the runner state document
    # {'state', 'nodes', 'links'}; otherwise it is a list of link dicts.
    from_runner = isinstance(all_states, dict)
    links = all_states.get('links', []) if from_runner else all_states
    for item in links:
        start_match = link['startId'] == item['startId']
        end_match = link['endId'] == item['endId']
        network_match = link['networkId'] == item['networkId']
        if start_match and end_match and network_match:
            if from_runner:
                return item['state']
            return item.get('type', '')
    return ''


def __get_cmd_batch(all_states, p2p_links):
    all_cmds = []
    all_dist = []
    for link in p2p_links:
        nw_id = link['networkId']
        __script = f'model_{nw_id}.compute_link_state(link)'
        n_lk = eval(__script, globals(), locals())  # pylint: disable=eval-used
        if n_lk is None:
            continue
        distance = n_lk.pop('distance', None)
        old_state = __get_state(link, all_states)
        put_up = old_state in ('DOWN', 'linkDown') \
            and n_lk['type'] == 'linkUp'
        if put_up or old_state in ('UNKNOWN', ''):
            all_cmds.append(n_lk)
            all_dist.append(distance)
        elif old_state in ('UP', 'linkUp', 'linkUpdate'):
            if n_lk['type'] == 'linkUp':
                n_lk['type'] = 'linkUpdate'
            all_cmds.append(n_lk)
            all_dist.append(distance)

    if tools.LOG_LEVEL == 'debug':
        msg = '\n-------------------- Netsim command --------------------\n'
        if len(all_cmds) > 0:
            for cmd, dist in zip(all_cmds, all_dist):
                if cmd['type'] == 'linkUp':
                    msg += FG.GREEN
                elif cmd['type'] == 'linkUpdate':
                    msg += FG.BLUE
                msg += f'{cmd}   distance = {dist:.2f}\n' + FG.RESET
        else:
            msg += FG.YELLOW + 'No command to send\n'
        print(msg)
    return all_cmds


def run_network_controller():
    """run_network_controller Main function for network controller

    This function starts the DIS interface and then enters an infinite loop
    where the DIS interface is checked for new positions and command are sent
    and link states are computed using link model. Commands to change link
    status are then sent to Netsim in batches.
    """
    dis.start_interface()
    p2p_links = tools.get_point_to_point_links()
    send_commands = {
        'nexen': False,
        'netsim': tools.SEND_NETSIM_COMMANDS,
        'lldlep': False
    }
    link_mgr = tools.get_link_mgr(send_commands)

    try:
        while dis.get_status() == 'running':
            time.sleep(tools.REFRESH_RATE)
            all_states = link_mgr.netsim_mgr.get_state()
            cmd_batch = __get_cmd_batch(all_states, p2p_links)
            link_mgr.netsim_mgr.send_batch(cmd_batch)
    except KeyboardInterrupt:
        print(FG.GREEN + 'Exiting on user request')
    except Exception as exc:
        print(FG.RED + 'An error occurred. Exiting...')
        raise exc
    finally:
        dis.stop_interface()


if __name__ == '__main__':
    run_network_controller()

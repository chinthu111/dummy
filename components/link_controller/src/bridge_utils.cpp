#include "bridge_utils.hpp"
#include "logging.hpp"
#include "system_command.hpp"
#include <boost/format.hpp>

namespace netsim
{
    namespace bridge_utils
    {
        void disable_all_comm()
        {
            const auto all_cmds = {
                "/sbin/ebtables -F", "/sbin/ebtables -P FORWARD DROP",
                "/sbin/ebtables -A FORWARD --ip-destination 224.0.0.117 -j DROP"
            };

            for (const auto &cmd : all_cmds)
            {
                run_system_command(cmd);
            }
        }

        void enable_bridge_comm(const std::string_view node1_mac_addr, const std::string_view node2_mac_addr)
        {
            NETSIM_LOG_ERROR << "Enabling bridge comm between " << node1_mac_addr << " and " << node2_mac_addr;

            const auto all_cmds = { // Enable Comms
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p ARP  -s %s -d %s -j ACCEPT") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p ARP  -s %s -d %s -j ACCEPT") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p IPv4 -s %s -d %s -j ACCEPT") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p IPv4 -s %s -d %s -j ACCEPT") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p IPv6 -s %s -d %s -j ACCEPT") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -p IPv6 -s %s -d %s -j ACCEPT") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -s %s -d Multicast  -j ACCEPT") % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -A FORWARD -s %s -d Multicast  -j ACCEPT") % node2_mac_addr)
            };

            for (const auto &cmd : all_cmds)
            {
                run_system_command(cmd);
            }
        }

        void disable_bridge_comm(const std::string_view node1_mac_addr, const std::string_view node2_mac_addr)
        {
            NETSIM_LOG_ERROR << "Disabling bridge comms between " << node1_mac_addr << " and " << node2_mac_addr;

            const auto all_cmds = {
                // Remove enable rules
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p ARP  -s %s -d %s -j ACCEPT || /bin/true") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p ARP  -s %s -d %s -j ACCEPT || /bin/true") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p IPv4 -s %s -d %s -j ACCEPT || /bin/true") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p IPv4 -s %s -d %s -j ACCEPT || /bin/true") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p IPv6 -s %s -d %s -j ACCEPT || /bin/true") % node1_mac_addr % node2_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -p IPv6 -s %s -d %s -j ACCEPT || /bin/true") % node2_mac_addr % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -s %s -d Multicast  -j ACCEPT || /bin/true") % node1_mac_addr),
                boost::str(boost::format("/sbin/ebtables -D FORWARD -s %s -d Multicast  -j ACCEPT || /bin/true") % node2_mac_addr)
            };

            for (const auto &cmd : all_cmds)
            {
                run_system_command(cmd);
            }
        }
    }
}

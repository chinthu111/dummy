#ifndef BRIDGE_UTILS_HPP_
#define BRIDGE_UTILS_HPP_

#include <string_view>

namespace netsim
{
    namespace bridge_utils
    {
        void disable_all_comm();

        void enable_bridge_comm(std::string_view node1_mac_addr, std::string_view node2_mac_addr);

        void disable_bridge_comm(std::string_view node1_mac_addr, std::string_view node2_mac_addr);
    }
}

#endif

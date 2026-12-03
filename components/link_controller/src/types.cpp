#include "types.hpp"
#include <boost/algorithm/string.hpp>
#include <boost/format.hpp>
#include <vector>

namespace netsim
{
    MacAddressOctets mac_address_octets_from_string(std::string_view mac_addr_str)
    {
        if (17U == mac_addr_str.length())
        {
            std::vector<std::string> octets;
            boost::algorithm::split(octets, mac_addr_str, boost::algorithm::is_any_of(":"));

            MacAddressOctets result;

            std::copy_n(octets.begin(), result.size(), result.begin());

            return result;
        }

        throw std::runtime_error(boost::str(boost::format("Invalid Mac Address supplied: %s") % mac_addr_str));
    }
}

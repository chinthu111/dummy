#ifndef TYPES_HPP_
#define TYPES_HPP_

#include <array>
#include <string>

namespace netsim
{
    typedef std::array<std::string, 6> MacAddressOctets; // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)

    MacAddressOctets mac_address_octets_from_string(std::string_view mac_addr_str);
}

#endif

#ifndef TC_FLOW_MANAGER_HPP_
#define TC_FLOW_MANAGER_HPP_

#include "types.hpp"
#include <boost/noncopyable.hpp>
#include <cstdint>
#include <map>
#include <optional>

namespace netsim
{
    class TcFlowManager : private boost::noncopyable // NOLINT(cppcoreguidelines-special-member-functions)
    {
    public:
        TcFlowManager();
        ~TcFlowManager();

        void LinkUp(const MacAddressOctets &endpoint_mac_addr,
                    uint64_t bandwidth_bits_per_second,
                    uint32_t latency_microseconds,
                    uint32_t jitter_microseconds,
                    uint8_t packet_loss_percentage,
                    uint8_t corruption_percentage);

        void LinkDown(const MacAddressOctets &endpoint_mac_addr);

        void LinkUpdate(const MacAddressOctets &endpoint_mac_addr,
                        std::optional<uint64_t> bandwidth_bits_per_second,
                        std::optional<uint32_t> latency_microseconds,
                        std::optional<uint32_t> jitter_microseconds,
                        std::optional<uint8_t> packet_loss_percentage,
                        std::optional<uint8_t> corruption_percentage);

        void UpdateMtu(uint32_t mtu);

    private:
        struct FlowDatum
        {
            uint32_t m_bandwidth_flow;
            uint32_t m_netem_flow;
            uint64_t m_bandwidth_bits_per_second;
            uint32_t m_latency_microseconds;
            uint32_t m_jitter_microseconds;
            uint8_t m_packet_loss_percentage;
            uint8_t m_corruption_percentage;
        };

        std::map<MacAddressOctets, FlowDatum> m_flow_data;
        uint32_t m_next_flow_id = 1U;
    };
}

#endif

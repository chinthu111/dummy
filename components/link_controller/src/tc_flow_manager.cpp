#include "tc_flow_manager.hpp"
#include "system_command.hpp"
#include <boost/format.hpp>

namespace
{
    using namespace netsim;
    using namespace std::string_literals;

    const auto TO_NETWORK_INTERFACE_NAME = "eth2"s;

    void create_top_level_qdisc()
    {
        run_system_command(boost::str(boost::format("/sbin/tc qdisc del root dev %1% || /bin/true") % TO_NETWORK_INTERFACE_NAME));

        run_system_command(boost::str(boost::format("/sbin/tc qdisc add dev %1% handle 1: root htb default 1") % TO_NETWORK_INTERFACE_NAME));
    }

    void create_flow(const MacAddressOctets &ep_mac, const uint32_t bw_flow_id, const uint32_t netem_flow_id, const uint64_t bandwidth_bits_per_second,
                     const uint32_t latency_microseconds, const uint32_t jitter_microseconds, const uint8_t packet_loss_percentage, const uint8_t corruption_percentage)
    {
        run_system_command(boost::str(boost::format("/sbin/tc class add dev %1% parent 1: classid 1:%2% htb rate %3% ceil %3%") %
                                      TO_NETWORK_INTERFACE_NAME % bw_flow_id % (bandwidth_bits_per_second > 0U ? bandwidth_bits_per_second : 0U)));
        run_system_command(boost::str(boost::format("/sbin/tc qdisc add dev %1% parent 1:%2% handle %3%: "
                                                  "netem latency %4%ms %5%ms 25%% loss %6%%% corrupt %7%%%") %
                                      TO_NETWORK_INTERFACE_NAME % bw_flow_id % netem_flow_id % (latency_microseconds / 1000U) %
                                      (jitter_microseconds / 1000U) % static_cast<uint32_t>(packet_loss_percentage) %
                                      static_cast<uint32_t>(corruption_percentage)));

        run_system_command(boost::str(boost::format("/sbin/tc filter add dev %1% protocol ip parent 1:0 prio 1 u32 "
                                                  "match u16 0x0800 0xFFFF at -2 match u32 0x%2%%3%%4%%5% 0xFFFFFFFF at -12 "
                                                  "match u16 0x%6%%7% 0xFFFF at -14 flowid 1:%8%") %
                                      TO_NETWORK_INTERFACE_NAME % ep_mac[2] % ep_mac[3] % ep_mac[4] % ep_mac[5] % ep_mac[0] % ep_mac[1] % bw_flow_id));
    }

    void update_bandwidth(const uint32_t bw_flow_id, const uint64_t bandwidth_bits_per_second)
    {
        run_system_command(boost::str(boost::format("/sbin/tc class replace dev %1% parent 1: classid 1:%2% htb rate %3% ceil %3%") %
                                      TO_NETWORK_INTERFACE_NAME % bw_flow_id % (bandwidth_bits_per_second > 0U ? bandwidth_bits_per_second : 0U)));
    }

    void update_netem(const uint32_t parent_flow_id,
                      const uint32_t netem_flow_id,
                      const uint32_t latency_microseconds,
                      const uint32_t jitter_microseconds,
                      const uint8_t packet_loss_percentage,
                      const uint8_t corruption_percentage)
    {
        run_system_command(boost::str(boost::format("/sbin/tc qdisc replace dev %1% parent 1:%2% handle %3%: "
                                                  "netem latency %4%ms %5%ms 25%% loss %6%%% corrupt %7%%%") %
                                      TO_NETWORK_INTERFACE_NAME % parent_flow_id % netem_flow_id % (latency_microseconds / 1000U) %
                                      (jitter_microseconds / 1000U) % static_cast<uint32_t>(packet_loss_percentage) %
                                      static_cast<uint32_t>(corruption_percentage)));
    }
}

namespace netsim
{
    TcFlowManager::TcFlowManager()
    {
        create_top_level_qdisc();
    }

    TcFlowManager::~TcFlowManager() = default;

    void TcFlowManager::LinkUp(const MacAddressOctets &endpoint_mac_addr,
                               const uint64_t bandwidth_bits_per_second,
                               const uint32_t latency_microseconds,
                               const uint32_t jitter_microseconds,
                               const uint8_t packet_loss_percentage,
                               const uint8_t corruption_percentage)
    {
        if (0 == m_flow_data.count(endpoint_mac_addr))
        {
            // We haven't previously received a link up for this link, so create the flow
            FlowDatum flow = {++m_next_flow_id, ++m_next_flow_id, bandwidth_bits_per_second, latency_microseconds,
                              jitter_microseconds, packet_loss_percentage, corruption_percentage};

            create_flow(endpoint_mac_addr, flow.m_bandwidth_flow, flow.m_netem_flow, bandwidth_bits_per_second, latency_microseconds, jitter_microseconds,
                        packet_loss_percentage, corruption_percentage);

            m_flow_data[endpoint_mac_addr] = flow;
        }
        else
        {
            // This link has previously been up, so a tc rule is already in place, so update the
            // existing rule.
            auto *ptr_flow = &m_flow_data[endpoint_mac_addr];

            update_bandwidth(ptr_flow->m_bandwidth_flow, bandwidth_bits_per_second);
            update_netem(ptr_flow->m_bandwidth_flow, ptr_flow->m_netem_flow, latency_microseconds, jitter_microseconds, packet_loss_percentage,
                         corruption_percentage);

            ptr_flow->m_bandwidth_bits_per_second = bandwidth_bits_per_second;
            ptr_flow->m_latency_microseconds = latency_microseconds;
            ptr_flow->m_jitter_microseconds = jitter_microseconds;
            ptr_flow->m_packet_loss_percentage = packet_loss_percentage;
            ptr_flow->m_corruption_percentage = corruption_percentage;
        }
    }

    void TcFlowManager::LinkDown(const MacAddressOctets & /*endpoint_mac_addr*/)
    {
        /*
         * Nothing to do for link down. Leave the rules in place on link down as ebtables is
         * blocking traffic.
         */
    }

    void TcFlowManager::LinkUpdate(const MacAddressOctets &endpoint_mac_addr,
                                   const std::optional<uint64_t> bandwidth_bits_per_second,
                                   const std::optional<uint32_t> latency_microseconds,
                                   const std::optional<uint32_t> jitter_microseconds,
                                   const std::optional<uint8_t> packet_loss_percentage,
                                   const std::optional<uint8_t> corruption_percentage)
    {
        auto *ptr_flow = &m_flow_data[endpoint_mac_addr];

        if (bandwidth_bits_per_second)
        {
            update_bandwidth(ptr_flow->m_bandwidth_flow, *bandwidth_bits_per_second);

            ptr_flow->m_bandwidth_bits_per_second = *bandwidth_bits_per_second;
        }

        if (latency_microseconds || jitter_microseconds || packet_loss_percentage || corruption_percentage)
        {
            const auto new_latency_microseconds = latency_microseconds.value_or(ptr_flow->m_latency_microseconds);
            const auto new_jitter_microseconds = jitter_microseconds.value_or(ptr_flow->m_jitter_microseconds);
            const auto new_packet_loss_percentage = packet_loss_percentage.value_or(ptr_flow->m_packet_loss_percentage);
            const auto new_corruption_percentage = corruption_percentage.value_or(ptr_flow->m_corruption_percentage);

            update_netem(ptr_flow->m_bandwidth_flow, ptr_flow->m_netem_flow, new_latency_microseconds, new_jitter_microseconds, new_packet_loss_percentage,
                         new_corruption_percentage);

            ptr_flow->m_latency_microseconds = new_latency_microseconds;
            ptr_flow->m_jitter_microseconds = new_jitter_microseconds;
            ptr_flow->m_packet_loss_percentage = new_packet_loss_percentage;
            ptr_flow->m_corruption_percentage = new_corruption_percentage;
        }
    }

    void TcFlowManager::UpdateMtu(const uint32_t mtu)
    {
        run_system_command(boost::str(boost::format("/sbin/ip link set mtu %1% dev %2%") % mtu % TO_NETWORK_INTERFACE_NAME));
    }
}

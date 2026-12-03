#ifndef DLEP_EMULATOR_H_
#define DLEP_EMULATOR_H_

#include "tc_flow_manager.hpp"
#include <boost/noncopyable.hpp>
#include <cstdint>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

class DlepClientImpl;

namespace LLDLEP // NOLINT
{
    class DlepService;
}

namespace netsim
{
    class DlepEmulator : private boost::noncopyable // NOLINT(cppcoreguidelines-special-member-functions)
    {
    public:
        DlepEmulator(std::string_view config_file_path, bool disabled);

        ~DlepEmulator();

        void Start();

        void Stop();

        void Restart();

        std::string GetPeerMacAddr() const;
        void SetPeerMacAddr(std::string_view peer_mac_addr);

        std::vector<std::string> GetPeers() const;

        std::vector<std::string> GetDestinations() const;

        void AddDestination(
            std::string_view mac_addr, std::string_view ipv4_addr,
            std::string_view peer_mac_addr, uint64_t current_datarate_transmit,
            uint64_t max_datarate_transmit, uint64_t current_datarate_receive,
            uint64_t max_datarate_receive, uint32_t latency,
            uint32_t jitter, uint8_t packet_loss, uint8_t corruption,
            uint8_t resources, uint8_t relative_link_quality_receive,
            uint8_t relative_link_quality_transmit);

        void UpdateDestination(
            std::string_view mac_addr, std::string_view peer_mac_addr,
            std::optional<uint64_t> current_datarate_transmit,
            std::optional<uint64_t> max_datarate_transmit,
            std::optional<uint64_t> current_datarate_receive,
            std::optional<uint64_t> max_datarate_receive,
            std::optional<uint32_t> latency, std::optional<uint32_t> jitter,
            std::optional<uint8_t> packet_loss, std::optional<uint8_t> corruption,
            std::optional<uint8_t> resources,
            std::optional<uint8_t> relative_link_quality_transmit,
            std::optional<uint8_t> relative_link_quality_receive);

        void DeleteDestination(std::string_view mac_addr);

        bool ExistsDestination(std::string_view mac_addr) const;

        void UpdateMtu(uint32_t mtu);

    private:
        std::string m_configFile;

        mutable std::mutex m_mutex;
        std::unique_ptr<DlepClientImpl> m_pDlepClient;
        std::unique_ptr<LLDLEP::DlepService> m_pDlepService;

        std::map<std::string, std::string> m_destinations;
        std::optional<std::string> m_peer_mac_addr;

        uint32_t m_currentMtu;

        TcFlowManager m_tcFlowManager;

        bool m_DlepDisabled;
    };

    class DestinationAlreadyExists : public std::runtime_error // NOLINT(cppcoreguidelines-special-member-functions)
    {
    public:
        DestinationAlreadyExists();
        ~DestinationAlreadyExists() override;
    };
} // namespace netsim
#endif

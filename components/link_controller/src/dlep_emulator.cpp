#include "dlep_emulator.hpp"
#include "dlep_client_impl.hpp"
#include "logging.hpp"
#include "system_command.hpp"
#include "types.hpp"
#include <DlepInit.h>
#include <algorithm>
#include <boost/algorithm/string.hpp>
#include <boost/format.hpp>
#include <regex>
#include <sstream>

namespace
{
    constexpr auto DEFAULT_MTU = 1500U;
    // std::regex macAddrRegex("^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$");

    /*
    TODO: These functions are not used, remove them?
    bool isValidMacAddress(const std::string &macAddrStr)
    {
        return std::regex_match(macAddrStr, macAddrRegex);
    }

    std::string getIpAddrFromDlepPeerId(const std::string &dlepPeerId)
    {
        std::vector<std::string> idSplit;
        boost::algorithm::split(idSplit, dlepPeerId, boost::algorithm::is_any_of(":"));

        if (2U != idSplit.size())
        {
            throw std::runtime_error(boost::str(boost::format("Invalid DLEP peer id: %s") % dlepPeerId));
        }

        return idSplit[0];
    }
    */
}

namespace dlep_utils
{
    LLDLEP::DlepMac dlep_mac_from_str(std::string_view mac_addr_str)
    {
        LLDLEP::DlepMac result;
        unsigned int bytes[6];

        if (std::sscanf(mac_addr_str.data(), "%02x:%02x:%02x:%02x:%02x:%02x", &bytes[0], &bytes[1], &bytes[2], &bytes[3], &bytes[4],
                        &bytes[5]) != 6)
        {
            throw std::runtime_error(std::string(mac_addr_str) + " is an invalid MAC address");
        }

        result.mac_addr.assign(&bytes[0], &bytes[6]);

        return result;
    }

    namespace metric_keys
    {
        using namespace std::string_literals;

        const auto IPV4_ADDR = "IPv4_Address"s;
        const auto CDRT = "Current_Data_Rate_Transmit"s;
        const auto MDRT = "Maximum_Data_Rate_Transmit"s;
        const auto CDRR = "Current_Data_Rate_Receive"s;
        const auto MDRR = "Maximum_Data_Rate_Receive"s;
        const auto LATENCY = "Latency"s;
        const auto RESOURCES = "Resources"s;
        const auto RLQT = "Relative_Link_Quality_Transmit"s;
        const auto RLQR = "Relative_Link_Quality_Receive"s;
        const auto MTU = "Maximum_Transmission_Unit"s;
    }

    LLDLEP::DataItems generate_dlep_data_items(
        const LLDLEP::ProtocolConfig *ptr_proto_config,
        const std::optional<std::string_view> ipv4_addr,
        const std::optional<uint64_t> current_datarate_transmit,
        const std::optional<uint64_t> max_datarate_transmit,
        const std::optional<uint64_t> current_datarate_receive,
        const std::optional<uint64_t> max_datarate_receive,
        const std::optional<uint32_t> latency,
        const std::optional<uint32_t> mtu,
        const std::optional<uint8_t> resources,
        const std::optional<uint8_t> relative_link_quality_transmit,
        const std::optional<uint8_t> relative_link_quality_receive)
    {
        using namespace metric_keys;
        LLDLEP::DataItems result;

        if (ipv4_addr)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s 1;%s") % IPV4_ADDR % *ipv4_addr)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (current_datarate_transmit)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % CDRT % *current_datarate_transmit)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (max_datarate_transmit)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % MDRT % *max_datarate_transmit)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (current_datarate_receive)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % CDRR % *current_datarate_receive)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (max_datarate_receive)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % MDRR % *max_datarate_receive)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (latency)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % LATENCY % *latency)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (mtu)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % MTU % *mtu)
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (resources)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % RESOURCES % static_cast<uint32_t>(*resources))
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (relative_link_quality_transmit)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % RLQT % static_cast<uint32_t>(*relative_link_quality_transmit))
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        if (relative_link_quality_receive)
        {
            LLDLEP::DataItem data_item(ptr_proto_config);
            std::istringstream str_stream(
                boost::str(boost::format("%s %s") % RLQR % static_cast<uint32_t>(*relative_link_quality_receive))
            );
            data_item.from_istringstream(str_stream);
            result.push_back(data_item);
        }

        return result;
    }

    std::string to_string(const LLDLEP::DlepService::ReturnStatus return_status)
    {
        switch (return_status)
        {
            case LLDLEP::DlepService::ReturnStatus::ok:
                return "ok";
            case LLDLEP::DlepService::ReturnStatus::invalid_data_item:
                return "invalid data item";
            case LLDLEP::DlepService::ReturnStatus::invalid_mac_address:
                return "invalid mac address";
            case LLDLEP::DlepService::ReturnStatus::destination_exists:
                return "destination exists";
            case LLDLEP::DlepService::ReturnStatus::destination_does_not_exist:
                return "destination does not exist";
            case LLDLEP::DlepService::ReturnStatus::peer_does_not_exist:
                return "peer does not exist";
            default:
                return "unknown return status";
        }
    }
} // namespace dlep_utils

namespace netsim
{
    DlepEmulator::DlepEmulator(const std::string_view config_file, const bool disabled)
        : m_configFile(config_file), m_currentMtu(DEFAULT_MTU), m_DlepDisabled(disabled)
    {
    }

    DlepEmulator::~DlepEmulator() { Stop(); }

    void DlepEmulator::Start()
    {
        if (m_DlepDisabled) {
            NETSIM_LOG_INFO << "Dlep service is disabled.";
            return;
        }

        std::lock_guard<std::mutex> guard(m_mutex);
        m_pDlepClient = std::make_unique<DlepClientImpl>(m_configFile);
        m_pDlepService.reset(LLDLEP::DlepInit(*m_pDlepClient));

        if (nullptr != m_pDlepService) {
            NETSIM_LOG_INFO << "DlepEmulator started.";
        }
    }

    void DlepEmulator::Stop()
    {
        std::lock_guard<std::mutex> guard(m_mutex);

        if (m_pDlepService)
        {
            m_pDlepService->terminate();
            m_pDlepService.reset(nullptr);
        }

        if (m_pDlepClient) {
            m_pDlepClient.reset(nullptr);
        }

        m_destinations.clear();
    }

    void DlepEmulator::Restart()
    {
        Stop();
        Start();
    }

    std::string DlepEmulator::GetPeerMacAddr() const
    {
        if (!m_peer_mac_addr)
        {
            throw std::runtime_error("No peer found");
        }

        return *m_peer_mac_addr;
    }

    void DlepEmulator::SetPeerMacAddr(std::string_view peer_mac_addr)
    {
        if (!this->m_peer_mac_addr)
        {
            NETSIM_LOG_INFO << "Setting new value of peer MAC address to " << peer_mac_addr;
        }
        else if (peer_mac_addr != this->m_peer_mac_addr.value())
        {
            NETSIM_LOG_WARNING << "Setting a different value of peer MAC address "
                               << peer_mac_addr << " than the old one";
        }

        this->m_peer_mac_addr.emplace(peer_mac_addr);
    }

    std::vector<std::string> DlepEmulator::GetPeers() const
    {
        std::lock_guard<std::mutex> guard(m_mutex);
        std::vector<std::string> peers;

        if (!m_DlepDisabled)
        {
            if (LLDLEP::DlepService::ReturnStatus::ok != m_pDlepService->get_peers(peers))
            {
                throw std::runtime_error("Failed to get peers");
            }
        }
        else if (m_peer_mac_addr)
        {
            peers.push_back(*m_peer_mac_addr);
        }

        return peers;
    }

    std::vector<std::string> DlepEmulator::GetDestinations() const
    {
        std::lock_guard<std::mutex> guard(m_mutex);
        std::vector<std::string> destinations;

        for (const auto &destination : m_destinations)
        {
            destinations.push_back(destination.second);
        }

        return destinations;
    }

    void DlepEmulator::AddDestination(std::string_view mac_addr,
                                     std::string_view ipv4_addr,
                                     std::string_view peer_mac_addr,
                                     const uint64_t current_datarate_transmit,
                                     const uint64_t max_datarate_transmit,
                                     const uint64_t current_datarate_receive,
                                     const uint64_t max_datarate_receive,
                                     const uint32_t latency,
                                     const uint32_t jitter,
                                     const uint8_t packet_loss,
                                     const uint8_t corruption,
                                     const uint8_t resources,
                                     const uint8_t relative_link_quality_receive,
                                     const uint8_t relative_link_quality_transmit)
    {
        std::lock_guard<std::mutex> guard(m_mutex);

        if (!m_DlepDisabled)
        {
            const auto result = m_pDlepService->destination_up(
                dlep_utils::dlep_mac_from_str(mac_addr),
                dlep_utils::generate_dlep_data_items(
                    m_pDlepService->get_protocol_config(), ipv4_addr, current_datarate_transmit, max_datarate_transmit,
                    current_datarate_receive, max_datarate_receive, latency, m_currentMtu, resources,
                    relative_link_quality_transmit, relative_link_quality_receive
                )
            );

            if (LLDLEP::DlepService::ReturnStatus::destination_exists == result)
            {
                throw DestinationAlreadyExists();
            }

            if (LLDLEP::DlepService::ReturnStatus::ok != result)
            {
                throw std::runtime_error(
                    boost::str(boost::format("Add destination failed: %s") % dlep_utils::to_string(result))
                );
            }
        }
        else
        {
            if (m_destinations.count(std::string(mac_addr)) == 1U) {
                throw DestinationAlreadyExists();
            }
        }

        SetPeerMacAddr(peer_mac_addr);

        m_tcFlowManager.LinkUp(
            mac_address_octets_from_string(mac_addr), current_datarate_transmit,
            latency, jitter, packet_loss, corruption
        );

        m_destinations[std::string(mac_addr)] = ipv4_addr;
    }

    void DlepEmulator::UpdateDestination(std::string_view mac_addr,
                                        std::string_view peer_mac_addr,
                                        const std::optional<uint64_t> current_datarate_transmit,
                                        const std::optional<uint64_t> max_datarate_transmit,
                                        const std::optional<uint64_t> current_datarate_receive,
                                        const std::optional<uint64_t> max_datarate_receive,
                                        const std::optional<uint32_t> latency,
                                        const std::optional<uint32_t> jitter,
                                        const std::optional<uint8_t> packet_loss,
                                        const std::optional<uint8_t> corruption,
                                        const std::optional<uint8_t> resources,
                                        const std::optional<uint8_t> relative_link_quality_transmit,
                                        const std::optional<uint8_t> relative_link_quality_receive)
    {
        std::lock_guard<std::mutex> guard(m_mutex);

        if (!m_DlepDisabled)
        {
            const auto result = m_pDlepService->destination_update(
                dlep_utils::dlep_mac_from_str(std::string(mac_addr)),
                dlep_utils::generate_dlep_data_items(
                    m_pDlepService->get_protocol_config(), std::nullopt, current_datarate_transmit,
                    max_datarate_transmit, current_datarate_receive, max_datarate_receive, latency, std::nullopt,
                    resources, relative_link_quality_transmit, relative_link_quality_receive
                )
            );

            if (LLDLEP::DlepService::ReturnStatus::ok != result)
            {
                throw std::runtime_error(boost::str(
                    boost::format("Update destination failed: %s") % dlep_utils::to_string(result)
                ));
            }
        }

        SetPeerMacAddr(peer_mac_addr);

        m_tcFlowManager.LinkUpdate(
            mac_address_octets_from_string(mac_addr), current_datarate_transmit,
            latency, jitter, packet_loss, corruption
        );
    }

    void DlepEmulator::DeleteDestination(std::string_view mac_addr)
    {
        std::lock_guard<std::mutex> guard(m_mutex);

        if (!m_DlepDisabled)
        {
            const auto result = m_pDlepService->destination_down(
                dlep_utils::dlep_mac_from_str(std::string(mac_addr)), LLDLEP::DataItems()
            );

            if (LLDLEP::DlepService::ReturnStatus::ok != result)
            {
                throw std::runtime_error(boost::str(
                    boost::format("Delete destination failed: %s") % dlep_utils::to_string(result)
                ));
            }
        }

        m_tcFlowManager.LinkDown(mac_address_octets_from_string(mac_addr));
        m_destinations.erase(std::string(mac_addr));
    }

    bool DlepEmulator::ExistsDestination(std::string_view mac_addr) const
    {
        std::lock_guard<std::mutex> guard(m_mutex);
        return (m_destinations.count(std::string(mac_addr)) == 1U);
    }

    void DlepEmulator::UpdateMtu(const uint32_t mtu)
    {
        constexpr auto mtu_min = 46U;
        constexpr auto mtu_max = 1500U;

        const auto clamped_mtu = std::clamp(mtu, mtu_min, mtu_max);
        std::vector<std::string> failures;

        std::lock_guard<std::mutex> guard(m_mutex);

        m_currentMtu = clamped_mtu;

        m_tcFlowManager.UpdateMtu(m_currentMtu);

        if (!m_DlepDisabled)
        {
            for (const auto &destination : m_destinations)
            {
                const auto result = m_pDlepService->destination_update(
                    dlep_utils::dlep_mac_from_str(destination.first),
                    dlep_utils::generate_dlep_data_items(
                        m_pDlepService->get_protocol_config(), std::nullopt,
                        std::nullopt, std::nullopt, std::nullopt, std::nullopt,
                        std::nullopt, m_currentMtu, std::nullopt, std::nullopt, std::nullopt
                    )
                );

                if (LLDLEP::DlepService::ReturnStatus::ok != result)
                {
                    NETSIM_LOG_ERROR << "Update MTU failed for: " << destination.first;
                    NETSIM_LOG_ERROR << "Result = " << dlep_utils::to_string(result);
                    failures.push_back(destination.first);
                }
            }

            if (!failures.empty())
            {
                throw std::runtime_error("Update MTU failed");
            }
        }
    }

    DestinationAlreadyExists::DestinationAlreadyExists() : std::runtime_error("Destination Already Exists") {}

    DestinationAlreadyExists::~DestinationAlreadyExists() = default;
}

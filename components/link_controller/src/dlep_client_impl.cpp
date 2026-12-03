#include "dlep_client_impl.hpp"
#include "logging.hpp"
#include <DlepInit.h>
#include <algorithm>
#include <boost/format.hpp>
#include <boost/lexical_cast.hpp>
#include <iomanip>
#include <libxml/parser.h>
#include <stdexcept>

namespace
{
    /// Metadata information about one configuration parameter.
    struct ConfigParameterInfo
    {
        /// Types that config parameters can have
        enum class ParameterType : uint8_t
        {
            UnsignedInteger,
            String,
            IPAddress,
            Boolean,
            ConfigFile, // special case of string
            ListOfUnsignedInteger
        };

        ParameterType m_type;

        /// Value to use for the parameter if none is supplied.
        /// If "", there is no default value.
        std::string m_default_value;

        /// Description of the parameter, printed in the usage message.
        std::string m_description;
    };

    typedef std::map<std::string, ConfigParameterInfo> ConfigParameterMapType;

    const ConfigParameterMapType PARAM_INFOS = {
        {"ack-timeout", {ConfigParameterInfo::ParameterType::UnsignedInteger, "3", "Seconds to wait for ACK signals"}},
        {"ack-probability",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "100", "Probability (%) of sending required ACK signals (for testing)"}},
        {"config-file", {ConfigParameterInfo::ParameterType::ConfigFile, "", "XML config file containing parameter settings"}},
        {"destination-advert-enable",
         {ConfigParameterInfo::ParameterType::Boolean, "0", "Should the modem run the Destination Advertisement protocol?"}},
        {"destination-advert-send-interval",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "5", "Time between sending Destination Advertisements"}},
        {"destination-advert-mcast-address",
         {ConfigParameterInfo::ParameterType::IPAddress, "225.6.7.8", "address to send Destination Advertisements to"}},
        {"destination-advert-port",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "33445", "UDP Port to send Destination Advertisements to"}},
        {"destination-advert-hold-interval",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "0", "Time to wait for Destination Advertisement after destination up"}},
        {"destination-advert-expire-count",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "0", "Time to keep Destination Advertisements"}},
        {"destination-advert-rf-id", {ConfigParameterInfo::ParameterType::ListOfUnsignedInteger, "", "RF ID of the local modem"}},
        {"destination-advert-iface",
         {ConfigParameterInfo::ParameterType::String, "emane0", "Interface that the destination discovery protocol uses, rf interface"}},
        {"discovery-iface",
         {ConfigParameterInfo::ParameterType::String, "eth0", "Interface that the router uses for the PeerDiscovery protocol"}},
        {"discovery-interval", {ConfigParameterInfo::ParameterType::UnsignedInteger, "60", "Time between sending PeerDiscovery signals"}},
        {"discovery-mcast-address",
         {ConfigParameterInfo::ParameterType::IPAddress, "224.0.0.117", "address to send PeerDiscovery signals to"}},
        {"discovery-port", {ConfigParameterInfo::ParameterType::UnsignedInteger, "854", "UDP Port to send PeerDiscovery signals to"}},
        {"discovery-ttl", {ConfigParameterInfo::ParameterType::UnsignedInteger, "255", "IP TTL to use on PeerDiscovery signals"}},
        {"discovery-enable", {ConfigParameterInfo::ParameterType::Boolean, "1", "Should the router run the PeerDiscovery protocol?"}},
        {"heartbeat-interval", {ConfigParameterInfo::ParameterType::UnsignedInteger, "60", "Time between sending Heartbeat signals"}},
        {"heartbeat-threshold", {ConfigParameterInfo::ParameterType::UnsignedInteger, "4", "Number of missed Heartbeats to tolerate"}},
        {"linkchar-autoreply",
         {
             ConfigParameterInfo::ParameterType::Boolean,
             "1",
             "Automatically send reply to linkchar requests?",
         }},
        {"local-type", {ConfigParameterInfo::ParameterType::String, "modem", "Which DLEP role to play, modem or router?"}},
        {"log-level", {ConfigParameterInfo::ParameterType::UnsignedInteger, "3", "1=most logging, 5=least"}},
        {"log-file", {ConfigParameterInfo::ParameterType::String, "dlep.log", "File to write log messages to"}},
        {"peer-type", {ConfigParameterInfo::ParameterType::String, "", "Peer Type data item value"}},
        {"peer-flags", {ConfigParameterInfo::ParameterType::UnsignedInteger, "0", "Flags field value of Peer Type data item"}},
        {"protocol-config-file",
         {ConfigParameterInfo::ParameterType::String, "/usr/etc/dlep/dlep-rfc-8175.xml", "XML file containing DLEP protocol configuration"}},
        {"protocol-config-schema",
         {ConfigParameterInfo::ParameterType::String, "/usr/etc/dlep/protocol-config.xsd", "XML schema file for protocol-config-file"}},
        {"send-tries", {ConfigParameterInfo::ParameterType::UnsignedInteger, "3", "Number of times to send a signal before giving up"}},
        {"session-address",
         {ConfigParameterInfo::ParameterType::IPAddress, "", "IP address that the modem listens on for session connections"}},
        {"session-iface", {ConfigParameterInfo::ParameterType::String, "", "Interface that the router uses for session connections"}},
        {"session-port",
         {ConfigParameterInfo::ParameterType::UnsignedInteger, "854", "TCP port number that the modem listens on for session connections"}},
        {"session-ttl", {ConfigParameterInfo::ParameterType::UnsignedInteger, "255", "IP TTL to use on session connections"}},
    };

    void print_data_items(std::string_view msg, const LLDLEP::DataItems &data_items)
    {
        if ((!data_items.empty()) && (!msg.empty()))
        {
            NETSIM_LOG_INFO << msg;
        }

        for (const auto &item : data_items)
        {
            NETSIM_LOG_INFO << item.to_string();
        }
    }

    void print_peer_info(const LLDLEP::PeerInfo &peer_info)
    {
        NETSIM_LOG_INFO << "peer id = " << peer_info.peer_id << "\n"
                        << "type = " << peer_info.peer_type << "\n"
                        << "heartbeat interval = " << peer_info.heartbeat_interval;
        if (!peer_info.extensions.empty())
        {
            NETSIM_LOG_INFO << "extensions = ";
            std::string comma;

            for (auto ext_id : peer_info.extensions)
            {
                // We cast extid to int because when ExtensionId is a uint8,
                // that's the same as an unsigned char and will be printed
                // as such without the cast.
                NETSIM_LOG_INFO << comma << int(ext_id);
                comma = ",";
            }
        }

        for (std::string exp_name : peer_info.experiment_names)
        {
            NETSIM_LOG_INFO << "experiment name = " << exp_name;
        }

        print_data_items("default metrics:", peer_info.data_items);

        if (!peer_info.destinations.empty())
        {
            NETSIM_LOG_INFO << "destinations:";

            for (auto mac : peer_info.destinations)
            {
                NETSIM_LOG_INFO << mac;
            }
        }
    }
} // namespace

DlepClientImpl::DlepClientImpl(std::string_view config_filename) : m_dlep_service(nullptr)
{
    load_defaults();
    parse_config_file(config_filename);
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, ConfigValue *ptr_conf_value)
{
    auto findval = m_config_map.find(param_name);

    if (findval != m_config_map.end())
    {
        *ptr_conf_value = findval->second;
    }
    else
    {
        throw BadParameterName(param_name);
    }
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, bool *ptr_value)
{
    ConfigValue conf_val;
    get_config_parameter(param_name, &conf_val);
    *ptr_value = boost::get<bool>(conf_val);
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, unsigned int *ptr_value)
{
    ConfigValue conf_val;
    get_config_parameter(param_name, &conf_val);
    *ptr_value = boost::get<unsigned int>(conf_val);
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, std::string *ptr_value)
{
    ConfigValue conf_val;
    get_config_parameter(param_name, &conf_val);
    *ptr_value = boost::get<std::string>(conf_val);
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, boost::asio::ip::address *ptr_value)
{
    ConfigValue conf_val;
    get_config_parameter(param_name, &conf_val);
    *ptr_value = boost::get<boost::asio::ip::address>(conf_val);
}

void DlepClientImpl::get_config_parameter(const std::string &param_name, std::vector<unsigned int> *ptr_value)
{
    ConfigValue conf_val;
    get_config_parameter(param_name, &conf_val);
    *ptr_value = boost::get<std::vector<unsigned int>>(conf_val);
}

void DlepClientImpl::load_defaults()
{
    for (auto const &param_item : PARAM_INFOS)
    {
        auto findval = m_config_map.find(param_item.first);

        // If there was no value for this parameter, set it
        // to the default.
        if (findval == m_config_map.end())
        {
            const std::string &default_val = param_item.second.m_default_value;

            // There may not even be a default value.
            if (!default_val.empty())
            {
                parse_parameter(param_item.first.c_str(), default_val.c_str());
            }
        }
    }
}

void DlepClientImpl::parse_config_file(std::string_view config_filename)
{
    xmlDocPtr xml_doc_ptr = xmlParseFile(std::string(config_filename).c_str());
    xmlNodePtr xml_node_ptr = xmlDocGetRootElement(xml_doc_ptr);

    // Use the xml2 parser to do the heavy lifting.

    if (xml_doc_ptr == nullptr)
    {
        throw std::runtime_error(boost::str(boost::format("%s config file was not parsed successfully") % config_filename));
    }

    if (xml_node_ptr == nullptr)
    {
        xmlFreeDoc(xml_doc_ptr);
        throw std::runtime_error(boost::str(boost::format("%s config file was empty") % config_filename));
    }

    if (xmlStrcmp(xml_node_ptr->name, (const xmlChar *)("config")))
    {
        xmlFreeDoc(xml_doc_ptr);
        throw std::runtime_error(boost::str(boost::format("%s config file must beging with <config>") % config_filename));
    }

    // set to false if any errors occur

    // Loop over the document nodes looking for parameters

    for (xml_node_ptr = xml_node_ptr->xmlChildrenNode; xml_node_ptr != nullptr; xml_node_ptr = xml_node_ptr->next)
    {
        // look for a <params> section
        if ((!xmlStrcmp(xml_node_ptr->name, (const xmlChar *)"params")))
        {
            for (xmlNodePtr param_node_ptr = xml_node_ptr->xmlChildrenNode; param_node_ptr != nullptr; param_node_ptr = param_node_ptr->next)
            {
                // Ignore "text" nodes. They don't seem to be needed.
                // Also ignore "comment" nodes.
                if ((!xmlStrcmp(param_node_ptr->name, (const xmlChar *)"text")) || (!xmlStrcmp(param_node_ptr->name, (const xmlChar *)"comment")))
                {
                    continue;
                }

                std::string param_val;

                // This is a simple non-list value.
                char *xml_node_val_ptr = (char *)xmlNodeListGetString(xml_doc_ptr, param_node_ptr->xmlChildrenNode, 1);
                param_val = std::string(xml_node_val_ptr);
                xmlFree(xml_node_val_ptr);

                parse_parameter((char *)param_node_ptr->name, (char *)param_val.c_str());
            }
        }
    }

    xmlFreeDoc(xml_doc_ptr);
}

void DlepClientImpl::parse_parameter(const char *param_name, const char *param_value)
{
    try
    {
        // see if we understand this parameter name
        const auto itr = PARAM_INFOS.find(param_name);

        if (itr != PARAM_INFOS.end())
        {
            const ConfigParameterInfo &cpi = itr->second;

            // Convert param_value to the expected type.

            if (cpi.m_type == ConfigParameterInfo::ParameterType::UnsignedInteger)
            {
                m_config_map[param_name] = boost::lexical_cast<unsigned int>(param_value);
            }
            else if (cpi.m_type == ConfigParameterInfo::ParameterType::Boolean)
            {
                m_config_map[param_name] = boost::lexical_cast<bool>(param_value);
            }
            else if (cpi.m_type == ConfigParameterInfo::ParameterType::String)
            {
                m_config_map[param_name] = std::string(param_value);
            }
            else if (cpi.m_type == ConfigParameterInfo::ParameterType::IPAddress)
            {
                m_config_map[param_name] = boost::asio::ip::address::from_string(param_value);
            }
            else if (cpi.m_type == ConfigParameterInfo::ParameterType::ListOfUnsignedInteger)
            {
                std::vector<unsigned int> vui;
                unsigned int uint_val = 0;
                std::stringstream str_stream(param_value);

                while (str_stream >> uint_val)
                {
                    vui.push_back(uint_val);

                    // skip over commas between numbers
                    if (str_stream.peek() == ',')
                    {
                        str_stream.ignore();
                    }
                }

                // If we didn't parse all the way to the end of the string,
                // there must have been non-numeric characters in the string,
                // and that's an error.
                if (!str_stream.eof())
                {
                    throw std::invalid_argument(param_value);
                }

                // If everything was successful, store the new parameter value
                m_config_map[param_name] = vui;
            }
            else if (cpi.m_type == ConfigParameterInfo::ParameterType::ConfigFile)
            {
                // This special-case type causes us to use param_value
                // as a config file. parseParameter() and
                // parseConfigFile() are mutually recursive.
                parse_config_file(param_value);
            }
            else
            {
                throw std::runtime_error(boost::str(boost::format("internal error: %d is not a valid parameter type") % int(cpi.m_type)));
            }
        }
        else
        {
            throw std::runtime_error(boost::str(boost::format("%s is not a valid parameter name") % param_name));
        }
    }
    catch (...)
    {
        throw std::runtime_error(boost::str(boost::format("%s is not a valid parameter value for %s") % param_value % param_name));
    }
}

void DlepClientImpl::SetDlepService(LLDLEP::DlepService *ptr_dlep_serv) { m_dlep_service = ptr_dlep_serv; }

bool DlepClientImpl::peer_init(const std::string &peer_id, LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "peer id = " << peer_id;
    print_data_items("session init data items to send:", data_items);

    return false; // no change
}

void DlepClientImpl::peer_up(const LLDLEP::PeerInfo &peer_info)
{
    NETSIM_LOG_INFO << "Peer up, ";
    print_peer_info(peer_info);
}

void DlepClientImpl::peer_update(const std::string &peer_id, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Peer update, peer = " << peer_id;
    print_data_items("", data_items);
}

void DlepClientImpl::peer_down(const std::string &peer_id) { NETSIM_LOG_INFO << "Peer down, peer id = " << peer_id; }

std::string DlepClientImpl::destination_up(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Destination up, peer = " << peer_id << " mac = " << mac_addr;
    print_data_items("", data_items);

    const auto status_name = LLDLEP::ProtocolStrings::Success;

    NETSIM_LOG_INFO << "Responding with status = " << status_name << "\n";

    return status_name;
}

void DlepClientImpl::destination_update(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Destination update, peer = " << peer_id << " mac = " << mac_addr;
    print_data_items("", data_items);
}

void DlepClientImpl::destination_down(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Destination down, peer = " << peer_id << " mac = " << mac_addr;
    print_data_items("", data_items);
}

void DlepClientImpl::linkchar_request(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Linkchar request, peer = " << peer_id << ", mac = " << mac_addr;
    print_data_items("", data_items);

    bool autoreply = false;
    get_config_parameter("linkchar-autoreply", &autoreply);

    if (autoreply)
    {
        LLDLEP::ProtocolConfig *proto_cfg_ptr = m_dlep_service->get_protocol_config();
        LLDLEP::DataItems data_items_with_status = data_items;

        // make the Status data item with status code == Success
        LLDLEP::Div_u8_string_t div{(uint8_t)proto_cfg_ptr->get_status_code_id(LLDLEP::ProtocolStrings::Success), "linkchar-autoreply"};
        LLDLEP::DataItem item_status{LLDLEP::ProtocolStrings::Status, div, proto_cfg_ptr};

        // Add the Status data item to the list we got from the linkchar request
        data_items_with_status.push_back(item_status);
        m_dlep_service->linkchar_reply(peer_id, mac_addr, data_items_with_status);
    }
}

void DlepClientImpl::linkchar_reply(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items)
{
    NETSIM_LOG_INFO << "Linkchar reply, peer = " << peer_id << ", mac = " << mac_addr;
    print_data_items("", data_items);
}

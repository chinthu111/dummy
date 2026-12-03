#ifndef DLEP_CLIENT_IMPL_H_
#define DLEP_CLIENT_IMPL_H_

#include <DlepClient.h>
#include <DlepService.h>
#include <string_view>
#include <map>


class DlepClientImpl : public LLDLEP::DlepClient
{
public:
    DlepClientImpl(std::string_view config_filename);

    void get_config_parameter(const std::string &param_name, ConfigValue *ptr_conf_value) override;

    void get_config_parameter(const std::string &param_name, bool *ptr_value) override;

    void get_config_parameter(const std::string &param_name, unsigned int *ptr_value) override;

    void get_config_parameter(const std::string &param_name, std::string *ptr_value) override;

    void get_config_parameter(const std::string &param_name, boost::asio::ip::address *ptr_value) override;

    void get_config_parameter(const std::string &param_name, std::vector<unsigned int> *ptr_value) override;

    bool peer_init(const std::string &peer_id, LLDLEP::DataItems &data_items) override;

    void peer_up(const LLDLEP::PeerInfo &peer_info) override;

    void peer_update(const std::string &peer_id, const LLDLEP::DataItems &data_items) override;

    void peer_down(const std::string &peer_id) override;

    std::string destination_up(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items) override;

    void destination_update(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items) override;

    void destination_down(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items) override;

    void linkchar_request(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items) override;

    void linkchar_reply(const std::string &peer_id, const LLDLEP::DlepMac &mac_addr, const LLDLEP::DataItems &data_items) override;

    void SetDlepService(LLDLEP::DlepService *ptr_dlep_serv);

private:
    /// Load configuration parameters from a file.
    /// @param[in] config_filename name of the configuration file to read
    void parse_config_file(std::string_view config_filename);

    /// Fill in default configuration parameter values.
    void load_defaults();

    /// Parse one configuration parameter and put it into the configuration
    /// database.
    /// @param[in] param_name string name of the parameter
    /// @param[in] param_value string value of the parameter
    void parse_parameter(const char *param_name, const char *param_value);

    /// Configuration database.
    /// Maps parameter names to their values.
    std::map<std::string, DlepClient::ConfigValue> m_config_map;

    LLDLEP::DlepService *m_dlep_service;
};

#endif

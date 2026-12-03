#include "api.hpp"
#include "bridge_utils.hpp"
#include "dlep_emulator.hpp"
#include "config.hpp"
#include "logging.hpp"
#include "link_monitoring.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <string>
#include <unistd.h>

using nlohmann::json;

namespace
{
    using namespace std::string_literals;

    const auto API_VERSION = "1.5.2"s;
    const auto API_URI_BASE = "/api/"s + API_VERSION;
    const long double BYTE_FACTOR = 8.0L;

    namespace param_names
    {
        using namespace std::string_literals;
        const auto IPV4_ADDR = "ipv4Addr"s;
        const auto CDRT = "currentDataRateTransmit"s;
        const auto MDRT = "maximumDataRateTransmit"s;
        const auto CDRR = "currentDataRateReceive"s;
        const auto MDRR = "maximumDataRateReceive"s;
        const auto LATENCY = "latency"s;
        const auto JITTER = "jitter"s;
        const auto LOSS = "loss"s;
        const auto CORRUPTION = "corruption"s;
        const auto MTU = "mtu"s;
        const auto RESOURCES = "resources"s;
        const auto RLQR = "relativeLinkQualityReceive"s;
        const auto RLQT = "relativeLinkQualityTransmit"s;
        const auto SOURCE_MAC_ADDR = "sourceMacAddr"s;
        const auto ALL_PARAMS = {
            IPV4_ADDR, CDRT, MDRT, CDRR, MDRR, LATENCY, JITTER, LOSS, CORRUPTION,
            MTU, RESOURCES, RLQR, RLQT, SOURCE_MAC_ADDR
        };

        bool all_params_available(const json &request_data)
        {
            for (const auto &param : ALL_PARAMS)
            {
                if (param == MTU)
                {
                    continue;
                }
                if (request_data.count(param) != 1)
                {
                    return false;
                }
            }

            return true;
        }
    }

    template <typename T>
    std::optional<T> get_optional_param(const json &request_data, const std::string &key)
    {
        if (request_data.contains(key))
        {
            return std::optional<T>(request_data[key]);
        }

        return std::nullopt;
    }

    namespace json_responses
    {
        std::string peers_response(const std::vector<std::string> &peers)
        {
            json result(peers);
            return result.dump();
        }

        std::string destinations_response(const std::vector<std::string> &destinations)
        {
            json result(destinations);
            return result.dump();
        }
    } // namespace json_responses
} // namespace

namespace netsim
{
    namespace api
    {
        served::multiplexer create(DlepEmulator &dlep_emulator, monitoring::LinkMonitor &link_monitor, std::string_view cmd_line) // NOLINT(readability-function-cognitive-complexity)
        {
            std::string hostname = link_monitor.GetHostname();
            served::multiplexer mux(API_URI_BASE); // multiplexer for handling API requests

            // NOLINTBEGIN(clang-diagnostic-unused-parameter)
            // Handling API endpoint: GET /peers
            mux.handle("/peers").get([&dlep_emulator](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /peers";
                    const auto peers = dlep_emulator.GetPeers();
                    res << json_responses::peers_response(peers);
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            // Handling API endpoint: GET /restart
            mux.handle("/restart").get([&dlep_emulator, &link_monitor](served::response &res, const served::request &req)
            {
                NETSIM_LOG_DEBUG << "GET /restart";

                bridge_utils::disable_all_comm();
                dlep_emulator.Restart();

                if (link_monitor.IsAvailable())
                {
                    try
                    {
                        link_monitor.UpdateAPIRequestList("stop");
                    }
                    catch (const std::exception &exc)
                    {
                        NETSIM_LOG_ERROR << "Error stopping link monitoring: " << exc.what() << '\n';
                    }
                }

                served::response::stock_reply(HttpStatusCode::SUCCESS, res);
            });

            // TODO: This should be GET /destinations but that was causing POST /destination/{id} to
            // failed with error 405: method_not. Not sure if it's a served bug, no time to check now so
            // using this hack.
            mux.handle("/get_destinations").get([&dlep_emulator](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /get_destinations";
                    const auto destinations = dlep_emulator.GetDestinations();
                    res << json_responses::destinations_response(destinations);
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            mux.handle("/destinations/{id}")
                // Handling API endpoint: POST /destinations/{id}
                .post([&dlep_emulator, &link_monitor](served::response &res, const served::request &req)
                {
                    try
                    {
                        NETSIM_LOG_DEBUG << "POST /destinations/" << req.params["id"];
                        json request_data = json::parse(req.body());

                        if (param_names::all_params_available(request_data))
                        {
                            const auto destination_mac_addr = req.params["id"];
                            const std::string peer_mac_addr = request_data[param_names::SOURCE_MAC_ADDR];

                            if (dlep_emulator.ExistsDestination(destination_mac_addr))
                            {
                                NETSIM_LOG_ERROR << "Destination " << destination_mac_addr << " already exists.";
                                served::response::stock_reply(HttpStatusCode::ERROR_DESTINATION_EXIST, res);
                                return;
                            }

                            bridge_utils::enable_bridge_comm(peer_mac_addr, destination_mac_addr);

                            dlep_emulator.AddDestination(
                                destination_mac_addr, std::string(request_data[param_names::IPV4_ADDR]),
                                peer_mac_addr, request_data[param_names::CDRT],
                                request_data[param_names::MDRT], request_data[param_names::CDRR],
                                request_data[param_names::MDRR], request_data[param_names::LATENCY],
                                request_data[param_names::JITTER], request_data[param_names::LOSS],
                                request_data[param_names::CORRUPTION], request_data[param_names::RESOURCES],
                                request_data[param_names::RLQR], request_data[param_names::RLQT]
                            );

                            if (link_monitor.IsAvailable())
                            {
                                try
                                {
                                    long long bandwidth_limit_transmit = request_data[param_names::CDRT];
                                    bandwidth_limit_transmit = std::llroundl(bandwidth_limit_transmit / BYTE_FACTOR);
                                    long long bandwidth_limit_rcv = request_data[param_names::CDRR];
                                    bandwidth_limit_rcv = std::llroundl(bandwidth_limit_rcv / BYTE_FACTOR);

                                    link_monitor.UpdateAPIRequestList(
                                        "start", peer_mac_addr, destination_mac_addr,
                                        bandwidth_limit_transmit, bandwidth_limit_rcv
                                    );
                                }
                                catch (const std::exception &exc)
                                {
                                    NETSIM_LOG_ERROR << "Error starting link monitoring: " << exc.what() << "\n";
                                }
                            }
                        }
                        else
                        {
                            NETSIM_LOG_ERROR << "Invalid add destination parameter";
                            served::response::stock_reply(HttpStatusCode::ERROR_INVALID_REQUEST_PARAMETER, res);
                        }
                    }
                    catch (const DestinationAlreadyExists &exc)
                    {
                        NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                        served::response::stock_reply(HttpStatusCode::ERROR_DESTINATION_EXIST, res);
                    }
                    catch (const std::exception &exc)
                    {
                        NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                        served::response::stock_reply(HttpStatusCode::ERROR_DESTINATION_EXIST, res);
                    }
                })

                // Handling API endpoint: PUT /destinations/{id}
                .put([&dlep_emulator, &link_monitor](served::response &res, const served::request &req)
                {
                    try
                    {
                        NETSIM_LOG_DEBUG << "PUT /destinations/" << req.params["id"];
                        json request_data = json::parse(req.body());

                        if (1U == request_data.count(param_names::SOURCE_MAC_ADDR))
                        {
                            const std::string peer_mac_addr = request_data[param_names::SOURCE_MAC_ADDR];
                            dlep_emulator.UpdateDestination(
                                req.params["id"], peer_mac_addr, get_optional_param<uint64_t>(request_data, param_names::CDRT),
                                get_optional_param<uint64_t>(request_data, param_names::MDRT),
                                get_optional_param<uint64_t>(request_data, param_names::CDRR),
                                get_optional_param<uint64_t>(request_data, param_names::MDRR),
                                get_optional_param<uint64_t>(request_data, param_names::LATENCY),
                                get_optional_param<uint64_t>(request_data, param_names::JITTER),
                                get_optional_param<uint64_t>(request_data, param_names::LOSS),
                                get_optional_param<uint64_t>(request_data, param_names::CORRUPTION),
                                get_optional_param<uint64_t>(request_data, param_names::RESOURCES),
                                get_optional_param<uint64_t>(request_data, param_names::RLQR),
                                get_optional_param<uint64_t>(request_data, param_names::RLQT)
                            );

                            if (link_monitor.IsAvailable())
                            {
                                try
                                {
                                    auto opt_transmit = get_optional_param<long long>(request_data, param_names::CDRT);
                                    auto opt_rcv = get_optional_param<long long>(request_data, param_names::CDRR);
                                    long long bandwidth_limit_transmit = -1;
                                    long long bandwidth_limit_rcv = -1;

                                    if (opt_transmit.has_value())
                                    {
                                        bandwidth_limit_transmit = std::llroundl(opt_transmit.value() / BYTE_FACTOR);
                                    }

                                    if (opt_rcv.has_value())
                                    {
                                        bandwidth_limit_rcv = std::llroundl(opt_rcv.value() / BYTE_FACTOR);
                                    }

                                    link_monitor.UpdateAPIRequestList(
                                        "start", peer_mac_addr, req.params["id"],
                                        bandwidth_limit_transmit, bandwidth_limit_rcv
                                    );
                                }
                                catch (const std::exception &exc)
                                {
                                    NETSIM_LOG_ERROR << "Error starting link monitoring: " << exc.what() << "\n";
                                }
                            }
                        }
                        else
                        {
                            NETSIM_LOG_ERROR << "Invalid update destination parameter " << param_names::SOURCE_MAC_ADDR;
                            served::response::stock_reply(HttpStatusCode::ERROR_INVALID_REQUEST_PARAMETER, res);
                        }
                    }
                    catch (const std::exception &exc)
                    {
                        NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                        served::response::stock_reply(HttpStatusCode::ERROR, res);
                    }
                })

                // Handling API endpoint: DEL /destinations/{id}
                .del([&dlep_emulator, &link_monitor](served::response &res, const served::request &req)
                {
                    try
                    {
                        NETSIM_LOG_DEBUG << "DELETE /destinations/" << req.params["id"];

                        const auto destination_mac_addr = req.params["id"];
                        const auto peer_mac_addr = dlep_emulator.GetPeerMacAddr();

                        bridge_utils::disable_bridge_comm(peer_mac_addr, destination_mac_addr);
                        dlep_emulator.DeleteDestination(destination_mac_addr);

                        if (link_monitor.IsAvailable())
                        {
                            try
                            {
                                link_monitor.UpdateAPIRequestList("stop", peer_mac_addr, destination_mac_addr);
                            }
                            catch (const std::exception &exc)
                            {
                                NETSIM_LOG_ERROR << "Error stopping link monitoring: " << exc.what() << "\n";
                            }
                        }
                    }
                    catch (const std::exception &exc)
                    {
                        NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                        served::response::stock_reply(HttpStatusCode::ERROR, res);
                    }
                });

            // Handling API endpoint: POST /mtu
            mux.handle("/mtu").post([&dlep_emulator](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "POST /mtu";
                    json request_data = json::parse(req.body());

                    if (1U == request_data.count(param_names::MTU))
                    {
                        dlep_emulator.UpdateMtu(request_data[param_names::MTU]);
                    }
                    else
                    {
                        NETSIM_LOG_ERROR << "No MTU supplied with request.";
                        served::response::stock_reply(HttpStatusCode::ERROR_INVALID_REQUEST_PARAMETER, res);
                    }
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            // Handling API endpoint: GET /ping, this endpoint is used for basic connectivity tests
            mux.handle("/ping").get([](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /ping";
                    json ping_res{{"ping", "pong"}};
                    res << ping_res.dump();
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            // Handling API endpoint: GET /state, for query infos about the link_controller process
            mux.handle("/state").get([&link_monitor, cmd_line, hostname](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /state";

                    std::string lm_avail = "False";
                    if (link_monitor.IsAvailable())
                    {
                        lm_avail = "True";
                    }

                    auto link_ctrl_ver = std::string(PROJECT_VER);

                    json state_res = {
                        {"pid", getpid()},
                        {"Hostname", hostname},
                        {"Command Line", std::string(cmd_line)},
                        {"Monitoring Available", lm_avail},
                        {"Link Controller Version", link_ctrl_ver}
                    };

                    if (link_monitor.IsAvailable())
                    {
                        state_res["Sampling Interval"] = link_monitor.GetSamplingInterval();
                    }

                    res << state_res.dump();
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            mux.handle("/sampling-interval/{value:\\d+}").post([&link_monitor, hostname](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /sampling-interval" << req.params["value"];

                    auto actual_val = link_monitor.GetSamplingInterval();
                    auto new_val = std::stoll(req.params["value"]);

                    std::string err_msg = "[ERROR from " + hostname + "]: The provided sampling interval(";
                    err_msg += std::to_string(new_val) + " sec) ";

                    if (new_val < 1)
                    {
                        err_msg += "is less than 1 sec. ";
                        res << err_msg;
                        served::response::stock_reply(HttpStatusCode::ERROR_INVALID_REQUEST_PARAMETER, res);
                    }
                    else if (new_val == actual_val)
                    {
                        err_msg += "is equal to the actual value(" + std::to_string(actual_val) + " sec). ";
                        res << err_msg;
                        served::response::stock_reply(HttpStatusCode::ERROR_DESTINATION_EXIST, res);
                    }
                    else
                    {
                        link_monitor.SetSamplingInterval(new_val);
                        served::response::stock_reply(HttpStatusCode::SUCCESS, res);
                    }
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            mux.handle("/link-config").get([hostname](served::response &res, const served::request &req)
            {
                try
                {
                    NETSIM_LOG_DEBUG << "GET /link-config";

                    std::string conf_filename = "/etc/netsim/link.config";
                    std::ifstream conf_file(conf_filename, std::ios_base::in);

                    if (!conf_file.is_open())
                    {
                        std::string err_msg = "[ERROR from " + hostname + "]: Could not open config file " + conf_filename;
                        res << err_msg;
                    }
                    else
                    {
                        std::stringstream buffer;
                        buffer << conf_file.rdbuf();
                        res << buffer.str();
                    }
                }
                catch (const std::exception &exc)
                {
                    NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
                    served::response::stock_reply(HttpStatusCode::ERROR, res);
                }
            });

            // NOLINTEND(clang-diagnostic-unused-parameter)

            return mux;
        }
    } // namespace api
} // namespace netsim

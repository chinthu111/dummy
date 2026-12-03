#ifndef LINK_MONITORING_HPP_
#define LINK_MONITORING_HPP_

#include "defs.hpp"
#include "database_handler.hpp"
#include <iostream>
#include <vector>
#include <array>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <sstream>
#include <thread>
#include <mutex>
#include <boost/process/io.hpp>
#include <boost/uuid/random_generator.hpp>
#include <boost/uuid/uuid_io.hpp>
#include <boost/asio/ip/host_name.hpp>
// #include <boost/asio.hpp>

/**
 * @brief Header file containing the link monitoring capabilities
 *
 * The purpose of this file is to implement functionalities for monitoring
 * traffic on the link. Monitoring is a bit misleading in this context, since
 * the purpose of this file is only to compute actual flow characteristics, for
 * example, computing the actual amount of data going through the link every
 * second(data rate). These computed link characteristics are then sent
 * to a remote monitoring machine running the ELK stack with the purpose to
 * display them there on suitable graphs.
 *
 * The computation of link data rate is done by calling the 'ebtables' command
 * line utility.
 *
 * For sending the results of link characteristics computations to the remote
 * monitoring machine, we will rely here on the Boost syslog library.
 *
 * For the first step, only data rate monitoring will be implemented here. Once
 * its functionality is fully tested, we will then implement the monitoring of
 * more link characteristics like the latency, jitter, rtt...etc.
 *
 */

/*
TODO: Consider user iptables/ebtables C-API instead of calling command line
utilities, which is a bad practice since it leads to poor code performances.
*/


BEGIN_NAMESPACE_MONITORING

using stringMap_t = std::unordered_map<std::string, std::string>;
using string2IntMap_t = std::unordered_map<std::string, long long>;

const auto DEFAULT_SAMPLING_INTERVAL = 5;

/**
 * @brief Definition of constants for table names
 *
 * I know about 'filter' and 'nat' tables. No clue what 'broute' table is used
 * for. Nevertheless, we also define it for completeness.
 */
static const std::string TABLE_FILTER = "filter";
static const std::string TABLE_NAT = "nat";
static const std::string TABLE_BROUTE = "broute";
static const std::array<std::string_view, 3> ALL_TABLES = {
    TABLE_FILTER,
    TABLE_NAT,
    TABLE_BROUTE
};

/**
 * @brief Definition of constants for chains
 */
static const std::string CHAIN_INPUT = "INPUT";
static const std::string CHAIN_FORWARD = "FORWARD";
static const std::string CHAIN_OUTPUT = "OUTPUT";
static const std::array<std::string_view, 3> ALL_CHAINS = {
    CHAIN_INPUT,
    CHAIN_FORWARD,
    CHAIN_OUTPUT
};

/**
 * @brief Definition of constants for policies
 */
static const std::string POLICY_ACCEPT = "ACCEPT";
static const std::string POLICY_DROP = "DROP";
static const std::string POLICY_RETURN = "RETURN";
static const std::array<std::string_view, 3> ALL_POLICIES = {
    POLICY_ACCEPT,
    POLICY_DROP,
    POLICY_RETURN
};


/**
 * @brief toLower()
 *
 * Convert an std::string to lower case
 *
 * @param input
 * @return std::string
 */
inline
std::string to_lower(std::string_view input) noexcept {
    std::string ret;
    ret.resize(input.length());
    std::transform(input.begin(), input.end(), ret.begin(), ::tolower);
    return ret;
}

/**
 * @brief toUpper()
 *
 * Convert an std::string to upper case
 *
 * @param input
 * @return std::string
 */
inline
std::string to_upper(std::string_view input) noexcept {
    std::string ret;
    ret.resize(input.length());
    std::transform(input.begin(), input.end(), ret.begin(), ::toupper);
    return ret;
}

bool is_in_list(std::string_view name, std::array<std::string_view, 3> list);

std::string get_all_names_str(std::array<std::string_view, 3> list);

template<typename T>
inline std::string to_string(T &ip_stream)
{
    std::stringstream my_ss;
    std::string line;

    while (std::getline(ip_stream, line))
    {
        my_ss << line << std::endl;
    }

    return my_ss.str();
}

std::vector<std::string> split_string(
    std::string_view to_split, char splitter = ' '
);

std::string strip_string(
    std::string_view to_strip, char stripper = ' ', std::string_view side = "both"
);

static std::string generate_hostname()
{
    auto hostname = boost::asio::ip::host_name();

    // if hostname isn't uniquely set, use a random ID (uuid) instead
    if (hostname == "localhost")
    {
        boost::uuids::random_generator uuid_generator;
        const auto uuid = uuid_generator();
        return "modem_" + to_string(uuid);
    }

    return hostname;
}


/**
 * @brief LinkMonitor encapsulate all functionalities for computing actual link
 * characteristics and sending results to the monitoring VM.
 *
 * The monitoring works by calling 'ebtables' cmd line utility to fetch
 * information about a specific chain(ex: 'FORWARD') contained inside a specific
 * table(ex: 'filter').
 *
 * That's why LinkMonitor object requires a table name and a chain name for its
 * construction. If one of these is not given, then the defaults, 'filter' table
 * and 'FORWARD' chain, are used.
 */
class LinkMonitor { // NOLINT(cppcoreguidelines-special-member-functions)
public:
    /**
     * @brief Construct a new Table object
     *
     * @param table_name Name of the table to be monitored
     * @param chain_name Name of the chain to be monitored
     * @param sampling_interval Time interval between each data record
     * @param influxdb_url url and port to an running influxdb instance.
     *        Default: http://10.10.0.3:8086
     * @param db_name Name of the influxdb database to be accessed
     */
    LinkMonitor(
        std::string_view table_name, std::string_view chain_name, long long sampling_interval = DEFAULT_SAMPLING_INTERVAL,
        std::string_view influxdb_url = "", std::string_view db_name = "");

    // Disable the default constructor
    LinkMonitor() = delete;

    // Disable copy constructor
    LinkMonitor(const LinkMonitor &other) = delete;

    // Disable copy assignment operator
    LinkMonitor &operator=(const LinkMonitor &other) = delete;
    /**
     * @brief Init the database handler
     *
     * This function init the database handler. It should be used when a
     * linkMonitor object has been created without proper influxdb url and
     * database name.
     *
     * @param influxdb_url
     * @param db_name
     */
    void InitDatabaseHandler(
        std::string_view influxdb_url, std::string_view db_name) {
        this->m_db_handler.InitDatabaseHandler(influxdb_url, db_name);
        this->m_monitoring_avail = true;
    }

    /**
     * @brief Get the Name of the table
     *
     * @return std::string_view the name of the table
     */
    std::string_view GetTableName() const noexcept {
        return this->m_table_name;
    }

    /**
     * @brief Get the Name of the chain
     *
     * @return std::string_view the name of the chain
     */
    std::string_view GetChainName() const noexcept {
        return this->m_chain_name;
    }

    /**
     * @brief Get the ebtables command
     *
     * @return std::string_view command
     */
    std::string GetCommand() const noexcept {
        return this->m_command;
    }

    /**
     * @brief Check whether monitoring is available, e.g the database handler is set
     *
     * @return true for false
     */
    bool IsAvailable() const noexcept {
        return m_monitoring_avail;
    }

    /**
     * @brief Set monitoring availability to the new state
     *
     * @return nothing
     */
    void SetAvailability(const bool new_state) noexcept {
        this->m_monitoring_avail = new_state;
    }

    /**
     * @brief Get the sampling interval for link monitoring
     *
     */
    long long GetSamplingInterval() const noexcept {
        return this->m_sampling_interval;
    }

    /**
     * @brief Set the sampling interval for link monitoring
     *
     */
    void SetSamplingInterval(long long new_sampling_interval) noexcept {
        //this->Pause();
        this->m_sampling_interval = new_sampling_interval;
        //this->Start();
    }

    /**
     * @brief Refresh the counters
     *
     * This methods execute the the 'ebtables' cmd line utility to generate
     * the counters.
     *
     */
    void RefreshCounters();

    /**
     * @brief Update the list of API requests
     *
     * Add the new pair to the map containing all API requests(m_all_api_requests)
     * and then start the link monitoring.
     *
     * @param api_cmd: Command from the API, either "start" or "stop"
     * @param src_mac: source mac address as string taken from API request
     * @param src_mac: destination mac address as string taken from API request
     * @param bandwidth_limit_transmit: current data rate transmit limit as
     *                                long long integer, taken from the API request
     * @param bandwidth_limit_rcv: current data rate received limit as
     *                           long long integer, taken from the API request
     */
    void UpdateAPIRequestList(std::string_view api_cmd, std::string_view src_mac = "", std::string_view dest_mac = "",
        long long bandwidth_limit_transmit = -1, long long bandwidth_limit_rcv = -1);

    /**
     * @brief Start link monitoring, e.g. start the thread which runs RefreshCounters()
     *
     * Add the new pair to the map containing all API requests(m_all_api_requests)
     * and then start the link monitoring.
     */
    void Start();

    /**
     * @brief Pause link monitoring, e.g stop thread execution
     */
    void Pause();

    /**
     * @brief Get the hostnamefor this actual linkVM
     *
     * @return const std::string
     */
    std::string GetHostname() const noexcept
    {
        return this->m_hostname;
    };

    /**
     * @brief Destroy the Link Monitor object
     *
     */
    ~LinkMonitor() {
        this->Pause();
    }


private:
    /**
     * @brief The name of the table
     *
     */
    const std::string_view m_table_name = TABLE_FILTER;

    /**
     * @brief The name of the table
     *
     */
    const std::string_view m_chain_name = CHAIN_FORWARD;

    long long m_sampling_interval = DEFAULT_SAMPLING_INTERVAL;

    DatabaseHandler m_db_handler;

    const std::string m_command = this->generate_cmd();

    std::thread m_thread;

    bool m_monitoring_avail = false;

    bool m_thread_stop_requested = false;

    std::mutex m_mutex;

    const std::string m_hostname = generate_hostname();

    /**
     * @brief Store API requests as list of key value pairs
     *
     * - The key is a combination of src and dest mac address as string, e.g.:
     *   key = "src:mac:addr_dest:mac:addr"
     *
     * - Value is current data rate transmit in kbps as unsigned int64, e.g.:
     *   value = currentDataRateTransmit/1000
     *
     * currentDataRateTransmit coming from the API is in bits per seconds.
     * Dividing it by 1000 converts it to kbps
     */
    string2IntMap_t m_all_api_requests = {};

    /**
     * @brief Store actual results we got from 'ebtables' in map object.
     *
     * Sample:
     * m_results = {
     *   {'chain_name', 'FORWARD'}, {'chain_policy', 'DROP'},
     *   {'protocol', 'IPv4'}, {'source_mac', '52:54:0:1:c9:1'},
     *   {'dest_mac', '52:54:0:1:c9:1'}, {'target', 'ACCEPT'},
     *   {'packet_count', '2477'}, {'byte_count', '334790'}
     *   {'data_rate', 2048}
     * }
     *
     */
    std::vector<stringMap_t> m_results = {};

    // std::vector<stringMap_t> m_last_results;

    std::string generate_cmd() noexcept;

    std::string execute_cmd() const;
};


END_NAMESPACE_MONITORING

#endif // include guard _LINK_MONITORING_HPP_

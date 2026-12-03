#include "logging.hpp"
#include "database_handler.hpp"
#include "link_monitoring.hpp"
#include <stdexcept>
#include <cmath>
#include <chrono>
#include <optional>
#include <boost/process/io.hpp>
#include <boost/process/search_path.hpp>
#include <boost/process/system.hpp>
#include <vector>


BEGIN_NAMESPACE_MONITORING

//================================================================================
//                Free functions
//================================================================================

bool is_in_list(std::string_view name, std::array<std::string_view, 3> list)
{
    for (auto elem: list)
    {
        if (name == elem)
        {
            return true;
        }
    }

    return false;
}

std::string get_all_names_str(std::array<std::string_view, 3> list)
{
    std::string ret;
    for (auto name: list)
    {
        ret += name;
        ret += ", ";
    }

    return ret;
}

std::vector<std::string> split_string(std::string_view to_split, const char splitter)
{
    std::vector<std::string> result;
    std::string single_item;

    for (auto elem: to_split)
    {
        if (elem != splitter && elem != '\n')
        {
            single_item += elem;
        }
        else if (!single_item.empty())
        {
            result.emplace_back(single_item);
            single_item.erase();
        }
    }

    if (!single_item.empty())
    {
        result.emplace_back(single_item);
    }

    return result;
}


// For ebtables counter output like ", pcnt = 12 -- bcnt = 3456", returns the
// token after "<key> =", or std::nullopt if the key is not present.
std::optional<std::string> value_after_key(const std::vector<std::string> &tokens, std::string_view key)
{
    for (size_t idx = 0; idx + 2 < tokens.size(); ++idx)
    {
        if (tokens[idx] == key && tokens[idx + 1] == "=")
        {
            return tokens[idx + 2];
        }
    }

    return std::nullopt;
}


// removes all characters "stripper" from the front and back of the string named "to_strip"
// and returns the stripped string.
// if "side" == both, strips from both the front and the back of the string
// if "side" == "front"/"left" or "back"/"right", strip only the requested side accordingly

std::string strip_string(const std::string_view to_strip, const char stripper, std::string_view side)
{
    std::string ret;
    size_t string_length = to_strip.size();
    std::size_t first{0};
    std::size_t last{string_length};

    if (side == "both" || side == "front" || side == "left")
    {
        for (size_t idx = 0; idx < string_length; ++idx)
        {
            if (to_strip[idx] != stripper && to_strip[idx] != '\n')
            {
                first = idx;
                break;
            }
        }
    }

    if (side == "both" || side == "back" || side == "right")
    {
        for (size_t idx = string_length; idx > 0; --idx)
        {
            if (to_strip[idx-1] != stripper && to_strip[idx-1] != '\n')
            {
                last = idx-1;
                break;
            }
        }
    }

    for (size_t idx = first; idx <= last; ++idx)
    {
        ret += to_strip[idx];
    }

    return ret;
}


//================================================================================
//                LinkMonitor
//================================================================================

LinkMonitor::LinkMonitor(
    std::string_view table_name, std::string_view chain_name, // NOLINT(bugprone-easily-swappable-parameters)
    const long long sampling_interval, std::string_view influxdb_url, std::string_view db_name)
    : m_table_name(table_name), m_chain_name(chain_name), m_sampling_interval(sampling_interval)
{
    if (!is_in_list(table_name, ALL_TABLES))
    {
        std::string valid_names = get_all_names_str(ALL_TABLES);
        std::string err_msg = "Invalid table name given: ";
        err_msg += table_name;
        err_msg += "\nPossible table names: " + valid_names + "\n";

        throw std::invalid_argument(err_msg);
    }

    if (!is_in_list(chain_name, ALL_CHAINS))
    {
        std::string valid_names = get_all_names_str(ALL_CHAINS);
        std::string err_msg = "Invalid chain name given: ";
        err_msg += chain_name;
        err_msg += "\nPossible chain names: " + valid_names + "\n";

        throw std::invalid_argument(err_msg);
    }

    if (!influxdb_url.empty() && !db_name.empty())
    {
        m_db_handler.InitDatabaseHandler(influxdb_url, db_name);
    }
}


//================================================================================
//                LinkMonitor::RefreshCounters()
//================================================================================
void LinkMonitor::RefreshCounters()
{
    NETSIM_LOG_INFO << "Refreshing link monitoring counters";

    const std::string output = this->execute_cmd();
    auto all_lines = split_string(output, '\n');
    size_t nbr_entries = 0;
    size_t entry_idx = 0;
    std::string chain_policy;
    stringMap_t result_map;
    this->m_results.clear();

    for (const auto &line : all_lines)
    {
        result_map.clear();

        if (line.starts_with("Bridge chain"))
        {
            auto splitted_comma = split_string(line, ',');
            auto nbr_entries_vec = split_string(splitted_comma[1], ':');
            auto nbr_entries_str = strip_string(nbr_entries_vec[1], ' ', "both");
            nbr_entries = std::stoul(nbr_entries_str);

            if (nbr_entries == 0)
            {
                break;
            }

            chain_policy = split_string(splitted_comma[2], ' ')[1];
            continue;
        }
        //else
        //{
        auto splitted_space = split_string(line, ' ');

        // Counters are looked up by name ("pcnt = N -- bcnt = M") instead of by
        // position, so rules with a different shape cannot shift the indexes.
        const auto pcnt = value_after_key(splitted_space, "pcnt");
        const auto bcnt = value_after_key(splitted_space, "bcnt");

        if (!pcnt || !bcnt)
        {
            continue;
        }

        // Only per-MAC-pair rules are monitored:
        //   -p IPv4 -s <src> -d <dst> -j ACCEPT , pcnt = N -- bcnt = M
        //   -s <src> -d Multicast -j ACCEPT , pcnt = N -- bcnt = M
        // Other rules (e.g. the default "-p IPv4 --ip-dst 224.0.0.117 -j DROP")
        // are skipped; parsing them by position used to crash link_controller.
        if (line.starts_with("-p"))
        {
            if (splitted_space.size() < 8 || splitted_space[2] != "-s" || splitted_space[4] != "-d" || splitted_space[6] != "-j") // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
            {
                continue;
            }

            result_map["protocol"] = splitted_space[1];

            if (result_map["protocol"] != "IPv4" and result_map["protocol"] != "IPv6")
            {
                continue;
            }

            result_map["chain_name"] = this->GetChainName();
            result_map["chain_policy"] = chain_policy;
            result_map["src_mac"] = splitted_space[3];   // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
            result_map["dest_mac"] = splitted_space[5];  // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
            result_map["target"] = splitted_space[7];    // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
        }
        else if (line.starts_with("-s"))
        {
            if (splitted_space.size() < 6 || splitted_space[2] != "-d" || splitted_space[4] != "-j") // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
            {
                continue;
            }

            result_map["protocol"] = "multicast";
            result_map["chain_name"] = this->GetChainName();
            result_map["chain_policy"] = chain_policy;
            result_map["src_mac"] = splitted_space[1]; // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
            result_map["dest_mac"] = "multicast";
            result_map["target"] = splitted_space[5]; // NOLINT(cppcoreguidelines-avoid-magic-numbers,readability-magic-numbers)
        }
        else
        {
            continue;
        }

        long long byte_count = 0;
        long long pkt_count = 0;

        try
        {
            byte_count = std::stoll(*bcnt);
            pkt_count = std::stoll(*pcnt);
        }
        catch (const std::exception &exc)
        {
            NETSIM_LOG_WARNING << "Skipping unparsable ebtables line '" << line << "': " << exc.what();
            continue;
        }

        result_map["flow_rate"] = std::to_string(
            std::lroundl(byte_count / this->GetSamplingInterval()) // NOLINT(bugprone-integer-division)
        );
        result_map["packet_count"] = std::to_string(
            std::lroundl(pkt_count / this->GetSamplingInterval()) // NOLINT(bugprone-integer-division)
        );

        this->m_results.emplace_back(result_map);
        ++entry_idx;
    } // end of loop over the lines generated by ebtables

    /*if (this->m_results.size() != nbr_entries)
    {
        std::string err_msg = "Something went wrong while refreshing link ";
        err_msg += "monitoring counters";
        throw std::runtime_error(err_msg);
    }*/

    if (!this->m_results.empty())
    {
        std::vector<influxdb::Point> batch;

        for (auto &entry : this->m_results)
        {
            NETSIM_LOG_INFO << "Source:     " << entry["src_mac"]
                            << " Dest:      " << entry["dest_mac"]
                            << " Data Rate: " << entry["flow_rate"] << "\n";

            const auto &proto = entry["protocol"];
            const auto &src_mac = entry["src_mac"];
            const auto &dest_mac = entry["dest_mac"];
            const auto &key = src_mac + "_" + dest_mac; // NOLINT(performance-inefficient-string-concatenation)

            if (m_all_api_requests.find(key) == m_all_api_requests.end())
            {
                continue;
            }

            long long flow_rate_limit = m_all_api_requests[key];
            const auto flow_rate = std::stoll(entry["flow_rate"]);
            const auto usage_percents = 100.0 * static_cast<double>(flow_rate)/static_cast<double>(flow_rate_limit);
            const auto pkt_count = std::stoll(entry["packet_count"]);

            //this->m_db_handler.WriteSingleRecord(
            //    src_mac, dest_mac, m_hostname, proto, pkt_count,
            //    flow_rate, flow_rate_limit, usage_percents
            //);
            batch.emplace_back(
                DatabaseHandler::CreatePoint(
                    src_mac, dest_mac, this->m_hostname, proto, pkt_count,
                    flow_rate, flow_rate_limit, usage_percents
                )
            );
        }

        this->m_db_handler.WriteRecord(batch);
    }
}


std::string strip_mac_leading_zeros(std::string_view mac_addr)
{
    std::string result;

    for (size_t idx = 0; idx < mac_addr.size(); ++idx)
    {
        if (idx == 0 && mac_addr[idx] == '0')
        {
            continue;
        }

        if (mac_addr[idx-1] == ':' && mac_addr[idx] == '0')
        {
            continue;
        }

        result += mac_addr[idx];
    }

    return result;
}


void LinkMonitor::UpdateAPIRequestList(
    std::string_view api_cmd, std::string_view src_mac, std::string_view dest_mac, // NOLINT(bugprone-easily-swappable-parameters)
    const long long bandwidth_limit_transmit, const long long bandwidth_limit_rcv) // NOLINT(bugprone-easily-swappable-parameters)
{
    const auto &strip_src_mac = strip_mac_leading_zeros(src_mac);
    const auto &strip_dest_mac = strip_mac_leading_zeros(dest_mac);

    const auto &key_transmit = strip_src_mac + "_" + strip_dest_mac;
    const auto &key_multicast_transmit = strip_src_mac + "_Multicast";

    const auto &key_rcv = strip_dest_mac + "_" + strip_src_mac;
    const auto &key_multicast_rcv = strip_dest_mac + "_Multicast";

    m_mutex.lock();

    if (api_cmd == "start")
    {
        if (bandwidth_limit_transmit > 0)
        {
            m_all_api_requests[key_transmit] = bandwidth_limit_transmit;
            m_all_api_requests[key_multicast_transmit] = bandwidth_limit_transmit;
        }

        if (bandwidth_limit_rcv > 0)
        {
            m_all_api_requests[key_rcv] = bandwidth_limit_rcv;
            m_all_api_requests[key_multicast_rcv] = bandwidth_limit_rcv;
        }
    }
    else // api_cmd == "stop"
    {
        if (src_mac.empty() && dest_mac.empty()) // NOLINT(bugprone-branch-clone)
        {
            m_all_api_requests.clear();
        }
        else
        {
            m_all_api_requests.erase(key_transmit);
            m_all_api_requests.erase(key_multicast_transmit);
            m_all_api_requests.erase(key_rcv);
            m_all_api_requests.erase(key_multicast_rcv);
        }
    }

    m_mutex.unlock();
}


void LinkMonitor::Start()
{
    if (!this->m_thread.joinable()) // thread is not running yet? then start it
    {
        const auto &start_running_func = [this](){
            m_mutex.lock();
            m_thread_stop_requested = false;
            m_mutex.unlock();

            while (!m_thread_stop_requested)
            {
                std::this_thread::sleep_for(std::chrono::seconds(m_sampling_interval));
                this->RefreshCounters();
            }
        };

        this->m_thread = std::thread(start_running_func);
        NETSIM_LOG_ERROR << "Link Monitoring Started";
    }
}


void LinkMonitor::Pause()
{
    if (this->m_thread.joinable()) // thread is running? then pause it
    {
        m_mutex.lock();
        m_thread_stop_requested = true;
        m_mutex.unlock();

        this->m_thread.join();

        NETSIM_LOG_ERROR << "Link Monitoring Stopped";
    }
}


std::string LinkMonitor::execute_cmd() const
{
    boost::process::ipstream out_stream;
    boost::process::ipstream err_stream;

    std::vector<std::string> cmd_args = {"-c", this->m_command};

    const int ret_code = boost::process::system(
        boost::process::search_path("sh"),
        cmd_args,
        boost::process::std_out > out_stream,
        boost::process::std_err > err_stream
    );

    if (ret_code != 0)
    {
        std::string err_msg = to_string(out_stream) + "\n";
        err_msg += to_string(err_stream);
        throw std::runtime_error(err_msg);
    }

    return to_string(out_stream);
}

std::string LinkMonitor::generate_cmd() noexcept
{
    auto exec = boost::process::search_path("ebtables");

    if (exec.empty())
    {
        std::string err_msg = "'ebtables' cmd line utility not found, ";
        err_msg += "Make sure it is installed on you system";
        NETSIM_LOG_FATAL << err_msg;

        this->m_mutex.lock();
        std::exit(EXIT_FAILURE); // NOLINT(concurrency-mt-unsafe)
        this->m_mutex.unlock();
    }

    // cmd = ebtables --table filter -L FORWARD --Lc --zero
    std::string cmd = exec.string() + " --table ";
    cmd += this->GetTableName();
    cmd += " -L ";
    cmd += this->GetChainName();
    cmd += " --Lc --zero";

    return cmd;
}

END_NAMESPACE_MONITORING

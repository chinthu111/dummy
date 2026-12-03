#include "api.hpp"
#include "link_monitoring.hpp"
#include "config.hpp"
#include "dlep_emulator.hpp"
#include "logging.hpp"
#include <boost/filesystem/string_file.hpp>
#include <boost/program_options.hpp>
#include <iostream>
#include <string>
//#include <span>

namespace
{
    using namespace netsim;

    namespace defaults
    {
        using namespace std::string_literals;
        const auto CONFIG_FILE_DEFAULT_PATH = \
            "/usr/etc/netsim/link_controller/dlep/ll_dlep_config.xml"s;
        const auto IP_ADDRESS = "0.0.0.0"s;
        const auto PORT = "8080"s;
    }

    boost::program_options::variables_map init_program_options(int argc, char **argv)
    {
        namespace po = boost::program_options;
        po::options_description desc("\nAllowed options");

        desc.add_options()
            ("help,h", "Produce this help message")
            ("version", "Display version information")
            (
                "ipAddress,a",
                po::value<std::string>()->default_value(defaults::IP_ADDRESS),
                "IP address for api. Default: 0.0.0.0"
            )
            (
                "port,p",
                po::value<std::string>()->default_value(defaults::PORT),
                "Port number for api. Default: 8080"
            )
            (
                "loggerType,l",
                po::value<logging::LoggerType>()->default_value(logging::LoggerType::SYSLOG),
                "Set logger type. Default: logging::LoggerType::SYSLOG"
            )
            (
                "verbosity,v",
                po::value<logging::Level>()->default_value(logging::Level::WARNING),
                "Set verbosity level. Default: logging::Level::WARNING"
            )
            ("disable-dlep,d", "Disable DLEP service")
            (
                "enable-monitoring",
                po::value<bool>()->default_value(true),
                "Enable link monitoring. Default: true"
            )
            (
                "sampling-interval",
                po::value<long long>()->default_value(NAMESPACE_MONITORING DEFAULT_SAMPLING_INTERVAL),
                "Time interval in seconds between each monitoring data record. Default: 5 sec"
            )
            (
                "influxdb-url",
                po::value<std::string>()->default_value("http://0.0.0.0:8087"),
                "Url to a running influxdb instance. Default: http://0.0.0.0:8087"
            )
            (
                "database-name",
                po::value<std::string>()->default_value("link_monitoring_db"),
                "The name of the database to use for storing monitoring data. Default: link_monitoring_db"
            );

        po::variables_map var_map;
        po::store(po::parse_command_line(argc, argv, desc), var_map);
        po::notify(var_map);

        if (var_map.count("help") > 0)
        {
            std::cout << PROJECT_NAME << ": " << PROJECT_VER << "\n\nUsage: "
                      << PROJECT_NAME << " [options]\n" << desc << "\n";

            std::exit(EXIT_SUCCESS); // NOLINT(concurrency-mt-unsafe)
        }

        if (var_map.count("version") > 0)
        {
            std::cout << PROJECT_NAME << ": " << PROJECT_VER << "\n";
            std::exit(EXIT_SUCCESS); // NOLINT(concurrency-mt-unsafe)
        }

        return var_map;
    }

    /* std::span is not supported in GCC 9.3.0, which is the latest compiler available in buildroot 2021
    std::string get_cmd_line_string(int argc, char **argv)
    {
        const auto &args = std::span(argv, size_t(argc));
        std::string cmd_line;

        for (const auto &param : args)
        {
            cmd_line += param;
            cmd_line += " ";
        }

        return cmd_line;
    }*/

    std::string get_cmd_line_string(int argc, char **argv)
    {
        std::string cmd_line;

        for (int idx = 0; idx < argc; ++idx)
        {
            cmd_line += argv[idx]; // NOLINT(cppcoreguidelines-pro-bounds-pointer-arithmetic)

            if (idx < argc - 1)
            {
                cmd_line += " ";
            }
        }

        return cmd_line;
    }
}


void check_link_monitor(monitoring::LinkMonitor &link_monitor,
    const long long sampling_interval, const bool enable_monitoring,
    std::string_view influxdb_url, std::string_view db_name)
{

    if (enable_monitoring)
    {
        try
        {
            link_monitor.InitDatabaseHandler(influxdb_url, db_name);
            std::string log_msg = "\nLink monitoring enabled with sampling interval ";
            log_msg += std::to_string(sampling_interval) + " seconds\n";
            NETSIM_LOG_ERROR << log_msg;
            link_monitor.Start();
        }
        catch (const std::exception &exc)
        {
            NETSIM_LOG_ERROR << "Caught exception: " << exc.what();
            std::string err_msg = "\nError while initializing link monitoring. Monitoring won't be available for this link\n";
            NETSIM_LOG_ERROR << err_msg;
        }
    }
}


int main(int argc, char **pArgv)
{
    int result = EXIT_FAILURE;

    try
    {
        auto options = init_program_options(argc, pArgv);

        netsim::logging::init_logging(
            options["loggerType"].as<netsim::logging::LoggerType>(),
            options["verbosity"].as<netsim::logging::Level>()
        );

        bool disable_dlep = options.count("disable-dlep") > 0;
        netsim::DlepEmulator dlep_emulator(defaults::CONFIG_FILE_DEFAULT_PATH, disable_dlep);
        dlep_emulator.Start();

        // monitoring parameters
        const auto enable_monitoring = options["enable-monitoring"].as<bool>();
        const auto sampling_interval = options["sampling-interval"].as<long long>();
        const auto influxdb_url = options["influxdb-url"].as<std::string>();
        const auto db_name = options["database-name"].as<std::string>();

        auto link_monitor = monitoring::LinkMonitor(
            monitoring::TABLE_FILTER, monitoring::CHAIN_FORWARD, sampling_interval
        );

        check_link_monitor(link_monitor, sampling_interval, enable_monitoring, influxdb_url, db_name);

        auto cmd_line = get_cmd_line_string(argc, pArgv);
        // Create the server and run with 10 handler threads.
        auto api = netsim::api::create(dlep_emulator, link_monitor, cmd_line);

        served::net::server server(
            options["ipAddress"].as<std::string>(),
            options["port"].as<std::string>(),
            api
        );

        constexpr auto max_num_threads = 10;
        server.run(max_num_threads);
        result = EXIT_SUCCESS;
    }
    catch (const std::exception &exc)
    {
        NETSIM_LOG_FATAL << exc.what();
    }
    catch (...)
    {
        NETSIM_LOG_FATAL << "Unknown exception caught";
    }

    return result;
}

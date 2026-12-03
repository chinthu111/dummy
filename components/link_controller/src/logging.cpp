#include "logging.hpp"
#include <boost/log/expressions.hpp>
#include <boost/log/sinks/sync_frontend.hpp>
#include <boost/log/sinks/syslog_backend.hpp>
#include <boost/smart_ptr/shared_ptr.hpp>
#include <iostream>
#include <stdexcept>

namespace
{
    boost::log::trivial::severity_level to_boost_log_level(const netsim::logging::Level level)
    {
        switch (level)
        {
            case netsim::logging::Level::FATAL:
                return boost::log::trivial::fatal;
            case netsim::logging::Level::ERROR:
                return boost::log::trivial::error;
            case netsim::logging::Level::WARNING:
                return boost::log::trivial::warning;
            case netsim::logging::Level::INFO:
                return boost::log::trivial::info;
            case netsim::logging::Level::DEBUG:
                return boost::log::trivial::debug;
            case netsim::logging::Level::TRACE:
                return boost::log::trivial::info;
            case netsim::logging::Level::UNKNOWN:
                [[fallthrough]];
            default:
                throw std::runtime_error("Unknown log level specified");
        }
    }

    void init_syslog()
    {
        auto core = boost::log::core::get();

        // Create a backend
        auto backend =
            boost::make_shared<boost::log::sinks::syslog_backend>(boost::log::keywords::facility = boost::log::sinks::syslog::user,
                                                                boost::log::keywords::use_impl = boost::log::sinks::syslog::native);

        // Set the straightforward level translator for the "Severity" attribute of type int
        backend->set_severity_mapper(boost::log::sinks::syslog::direct_severity_mapping<int>("Severity"));

        // Wrap it into the frontend and register in the core.
        // The backend requires synchronization in the frontend.
        core->add_sink(boost::make_shared<boost::log::sinks::synchronous_sink<boost::log::sinks::syslog_backend>>(backend));
    }
}

namespace netsim
{
    namespace logging
    {
        std::string to_string(const LoggerType logger_type)
        {
            switch (logger_type)
            {
                case LoggerType::CONSOLE:
                    return "CONSOLE";
                case LoggerType::SYSLOG:
                    return "SYSLOG";
                default:
                    return "UNKNOWN";
            }
        }

        LoggerType logger_type_from_string(std::string_view logger_type_str)
        {
            if ("CONSOLE" == logger_type_str)
            {
                return LoggerType::CONSOLE;
            }
            if ("SYSLOG" == logger_type_str)
            {
                return LoggerType::SYSLOG;
            }

            return LoggerType::UNKNOWN;
        }

        std::ostream &operator<<(std::ostream &out_stream, const LoggerType logger_type)
        {
            out_stream << to_string(logger_type);

            return out_stream;
        }

        std::istream &operator>>(std::istream &in_stream, LoggerType &logger_type)
        {
            std::string str(std::istreambuf_iterator<char>(in_stream), {});
            logger_type = logger_type_from_string(str);

            return in_stream;
        }

        std::string to_string(const Level level)
        {
            switch (level)
            {
                case Level::FATAL:
                    return "FATAL";
                case Level::ERROR:
                    return "ERROR";
                case Level::WARNING:
                    return "WARNING";
                case Level::INFO:
                    return "INFO";
                case Level::DEBUG:
                    return "DEBUG";
                case Level::TRACE:
                    return "TRACE";
                default:
                    return "UNKNOWN";
            }
        }

        Level level_from_string(std::string_view level_str)
        {
            if ("FATAL" == level_str)
            {
                return Level::FATAL;
            }
            if ("ERROR" == level_str)
            {
                return Level::ERROR;
            }
            if ("WARNING" == level_str)
            {
                return Level::WARNING;
            }
            if ("INFO" == level_str)
            {
                return Level::INFO;
            }
            if ("DEBUG" == level_str)
            {
                return Level::DEBUG;
            }
            if ("TRACE" == level_str)
            {
                return Level::TRACE;
            }

            return Level::UNKNOWN;
        }

        std::ostream &operator<<(std::ostream &out_stream, const Level level)
        {
            out_stream << to_string(level);

            return out_stream;
        }

        std::istream &operator>>(std::istream &in_stream, Level &level)
        {
            std::string str(std::istreambuf_iterator<char>(in_stream), {});

            level = level_from_string(str);

            return in_stream;
        }

        void init_logging(const LoggerType logger_type, const Level level)
        {
            boost::log::core::get()->set_filter(boost::log::trivial::severity >= to_boost_log_level(level));

            if (logging::LoggerType::CONSOLE == logger_type)
            {
                // Nothing special to do here as the default behaviour is
                // logging to console
            }
            else if (logging::LoggerType::SYSLOG == logger_type)
            {
                init_syslog();
            }
            else
            {
                throw std::runtime_error("Unknown logger type specified");
            }
        }
    } // end namespace logging
} // end namespace netsim

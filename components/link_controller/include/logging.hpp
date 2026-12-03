#ifndef LOGGER_HPP_
#define LOGGER_HPP_

#include <boost/log/trivial.hpp>
#include <iosfwd>
#include <string>
#include <string_view>

namespace netsim
{
    namespace logging
    {
        enum class LoggerType : std::uint8_t
        {
            CONSOLE = 0,
            SYSLOG,
            UNKNOWN
        };

        enum class Level : std::uint8_t
        {
            FATAL = 0,
            ERROR,
            WARNING,
            INFO,
            DEBUG,
            TRACE,
            UNKNOWN
        };

        std::string to_string(LoggerType logger_type);

        LoggerType logger_type_from_string(std::string_view logger_type_str);

        std::ostream &operator<<(std::ostream &out_stream, LoggerType logger_type);

        std::istream &operator>>(std::istream &in_stream, LoggerType &logger_type);

        std::string to_string(Level level);

        Level level_from_string(std::string_view level_str);

        std::ostream &operator<<(std::ostream &out_stream, Level level);

        std::istream &operator>>(std::istream &in_stream, Level &level);

        void init_logging(LoggerType logger_type, Level level);
    }
}

#define NETSIM_LOG_FATAL   BOOST_LOG_TRIVIAL(fatal)   << __FILE__ << ":" << __LINE__ << " "
#define NETSIM_LOG_ERROR   BOOST_LOG_TRIVIAL(error)   << __FILE__ << ":" << __LINE__ << " "
#define NETSIM_LOG_WARNING BOOST_LOG_TRIVIAL(warning) << __FILE__ << ":" << __LINE__ << " "
#define NETSIM_LOG_INFO    BOOST_LOG_TRIVIAL(info)    << __FILE__ << ":" << __LINE__ << " "
#define NETSIM_LOG_DEBUG   BOOST_LOG_TRIVIAL(debug)   << __FILE__ << ":" << __LINE__ << " "
#define NETSIM_LOG_TRACE   BOOST_LOG_TRIVIAL(trace)   << __FILE__ << ":" << __LINE__ << " "

#endif

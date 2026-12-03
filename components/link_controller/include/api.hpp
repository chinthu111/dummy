#ifndef API_H_
#define API_H_

#include "link_monitoring.hpp"
#include <served/served.hpp>

namespace netsim
{
    class DlepEmulator;

    namespace api
    {
        served::multiplexer create(
            DlepEmulator &dlep_emulator, monitoring::LinkMonitor &link_monitor, std::string_view cmd_line);

        enum HttpStatusCode : uint16_t
        {
            SUCCESS = 200,
            ERROR = 400,
            ERROR_DESTINATION_EXIST = 409,
            ERROR_INVALID_REQUEST_PARAMETER = 422
        };
    }
}

#endif

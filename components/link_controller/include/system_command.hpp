#ifndef SYSTEM_COMMAND_HPP_
#define SYSTEM_COMMAND_HPP_

#include <stdexcept>
#include <string>
#include <string_view>

namespace netsim
{
    class SystemCommandError : public std::runtime_error // NOLINT(cppcoreguidelines-special-member-functions)
    {
    public:
        SystemCommandError(std::string_view command, int return_code, std::string_view std_out, std::string_view std_err);

        ~SystemCommandError() override;
    };

    void run_system_command(std::string_view command, std::string *ptr_stdout_result = nullptr);
}

#endif

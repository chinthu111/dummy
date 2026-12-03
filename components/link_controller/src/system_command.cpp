#include "system_command.hpp"
#include "logging.hpp"
#include <boost/process/io.hpp>
#include <boost/process/search_path.hpp>
#include <boost/process/system.hpp>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

namespace
{
    std::string make_system_command_error_str(std::string_view command,
                                            const int return_code,
                                            std::string_view std_out,
                                            std::string_view std_err)
    {
        NETSIM_LOG_ERROR << "LAF:" << std_err;

        std::stringstream str_stream;

        str_stream << "Error running system command\n"
                   << "command = \"" << command << "\"\n"
                   << "return code= \"" << return_code << "\"\n"
                   << "stdout = \"" << std_out << "\"\n"
                   << "stderr = \"" << std_err << "\"";

        return str_stream.str();
    }

    std::string to_string(boost::process::ipstream &ipstream)
    {
        std::stringstream str_stream;

        std::string line;

        while (std::getline(ipstream, line))
        {
            str_stream << line << "\n";
        }

        return str_stream.str();
    }
} // namespace

namespace netsim
{
    SystemCommandError::SystemCommandError(std::string_view command,
                                         const int return_code,
                                         std::string_view std_out,
                                         std::string_view std_err)
        : std::runtime_error(make_system_command_error_str(command, return_code, std_out, std_err))
    {
    }

    SystemCommandError::~SystemCommandError() = default;

    void run_system_command(std::string_view command, std::string *ptr_stdout_result)
    {
        NETSIM_LOG_ERROR << "Running system command: " << command;

        boost::process::ipstream err;
        boost::process::ipstream out;

        std::vector<std::string> args{"-c", std::string(command)};

        const auto result =
            boost::process::system(boost::process::search_path("sh"), args, boost::process::std_out > out, boost::process::std_err > err);

        if (0 != result)
        {
            throw SystemCommandError(command, result, to_string(out), to_string(err));
        }

        if (ptr_stdout_result != nullptr)
        {
            out >> *ptr_stdout_result;
        }
    }
} // namespace netsim

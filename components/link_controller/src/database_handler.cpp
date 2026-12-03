#include "database_handler.hpp"
#include <algorithm>
#include <exception>


//================================================================================
//                DatabaseHandler
//================================================================================

std::vector<std::string> DatabaseHandler::GetAllDataBaseNames() const
{
    std::vector<std::string> ret;
    std::vector<influxdb::Point> all_db;

    if (this->m_db != nullptr)
    {
        all_db = this->m_db->query("SHOW DATABASES");
    }

    for (const auto &item : all_db)
    {
        // Example entries: "name=_internal", "name=link_monitoring_db"
        // everything after "name=" represent the database name we want
        auto entry = item.getTags();
        const int first_pos = 5;
        std::string db_name;

        if (entry.starts_with("name=_internal"))
        {
            continue;
        }

        const auto &op_filter = [](char cha){
            return cha != '\0';
        };

        std::copy_if(
            entry.cbegin() + first_pos, entry.cend(),
            std::back_inserter(db_name), op_filter
        );

        ret.emplace_back(db_name);
    }

    return ret;
}


std::thread DatabaseHandler::WriteToDatabase(const stringMap_t &values) const
{
    const auto &write_to_db = [&](){
        auto data = influxdb::Point("data_rate");

        for (const auto &entry : values)
        {
            if (entry.first == "source_addr" || entry.first == "dest_addr" || entry.first == "host")
            {
                data = data.addTag(entry.first, entry.second);
            }
            else
            {
                data = data.addField(entry.first, entry.second);
            }
        }

        if (this->m_db != nullptr)
        {
            this->m_db->write(std::move(data));
        }
    };

    auto thr = std::thread(write_to_db);
    thr.join();
    return thr;
}

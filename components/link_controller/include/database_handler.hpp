#ifndef DATABASE_HANDLER_HPP_
#define DATABASE_HANDLER_HPP_

#include "logging.hpp"
#include <InfluxDB.h>
#include <InfluxDBFactory.h>
#include <thread>
#include <iostream>
#include <unordered_map>


/**
 * @brief DatabaseHandler
 *
 * This object encapsulates all necessary routines to read and write link
 * monitoring data to an influxdb system running on a remote monitoring VM.
 *
 */
class DatabaseHandler // NOLINT(cppcoreguidelines-special-member-functions)
{
    using stringMap_t = std::unordered_map<std::string, std::string>;

public:
    /**
     * @brief Construct a new Database Handler object
     *
     * This creates a database handler object from an url and the name of the
     * database to be accessed for reading and writing data. Upon creation,
     * the database handler object connect to influxdb in order to fetch some
     * basic information.
     *
     * The url is formed like: <PROTOCOL>://<IP_ADDR>:<INFLUXDB_PORT>.
     * Example: http://sample-ip:8086
     *
     * The db_name is any name. If thus database is not yet available on
     * influxdb, it is automatically created in the constructor.
     *
     * @param influxdb_url the url and port of a running influxdb instance,
     * e.g http://sample-ip:8086
     * @param db_name the name of the database to be accessed.
     * It is automatically created by the constructor if not yet on influxdb
     */
    DatabaseHandler(std::string_view influxdb_url, std::string_view db_name)
        : m_db_url{std::string(influxdb_url) + "?db=" + std::string(db_name)},
          m_db{influxdb::InfluxDBFactory::Get(m_db_url)}
    {
        this->m_db->createDatabaseIfNotExists();
    }

    /**
     * @brief Default constructor
     *
     * Does nothing!
     */
    DatabaseHandler() = default;

    // Disable copy constructor
    DatabaseHandler(const DatabaseHandler &other) = delete;

    // Disable copy assignment operator
    DatabaseHandler &operator=(const DatabaseHandler &other) = delete;
    /**
     * @brief Set the Url And Database Name
     *
     * This function is intended to be used upon default construction in order
     * to set valid url and database name and to establish a database connection
     *
     * @param influxdb_url
     * @param db_name
     */
    void InitDatabaseHandler(
        std::string_view influxdb_url, std::string_view db_name) {
        m_db_url = std::string(influxdb_url) + "?db=" + std::string(db_name);
        m_db = influxdb::InfluxDBFactory::Get(m_db_url);
        this->m_db->createDatabaseIfNotExists();
    }

    /**
     * @brief Get the names Databases available on the remote InfluxDB instance
     *
     * @return const std::vector<std::string>
     */
    std::vector<std::string> GetAllDataBaseNames() const;


    /**
     * @brief Create an influxDB point, e.g. a single influxDB record which can be written to the database
     *
     * @param src source address (MAC)
     * @param dest destination address (MAC or "multicast")
     * @param host hostname of the linkVM generating this record in the database
     * @param proto protocol for this record, e.g. IPV4, IPV6 or multicast
     * @param pkt_count number of packets that flow through the link
     * @param flow_rate actual flow rate in bps
     * @return the thread executing WriteLinkDataRate() function
     */
    static influxdb::Point CreatePoint(
        std::string_view src_mac, std::string_view dest_mac, std::string_view host, std::string_view proto,
        long long pkt_count, long long flow_rate_bps, long long flow_rate_limit_bps, double usage_percents)
    {
        auto point = influxdb::Point("data_rate")
                         .addTag("src_mac", src_mac)
                         .addTag("dest_mac", dest_mac)
                         .addTag("host", host)
                         .addTag("protocol", proto)
                         .addField("number_packets", pkt_count)
                         .addField("number_bytes", flow_rate_bps)
                         .addField("data_rate_limit", flow_rate_limit_bps)
                         .addField("usage_percents", usage_percents);
        return point;
    }


    /**
     * @brief Write a single record to influxDB database, so called InfluxDB point
     *
     * This function write one entry in the influxdb database. The entry content
     * information about the source and destination addresses, the packet count
     * and the flow rate.
     *
     * Asynchronous write to the database(Not working yet):
     * A write request to influxdb takes a few milliseconds in normal cases. If
     * influxdb is temporarily not available or is otherwise busy with other
     * stuffs, a write request then takes much longer, which may block the
     * execution of the entire link_controller code. To avoid this blocking,
     * function is implemented so to run asynchronously, e.g. it runs in its
     * separate thread.
     *
     * The thread in this function should run and exit automatically once the
     * write transaction with the database has successfully completed. A manual
     * thread join is therefore not implemented here. But for cases where a
     * caller to this function may want to make sure that the write transaction
     * to the database has successfully completed before doing further things,
     * this function returns an object representing the thread where it
     * is being executed.
     *
     * @param point influxDB object containing record to be written to the database
     * @return nothing
     */
    template<typename T>
    void WriteRecord(T &rec) const
    {
        //const auto &write_to_db = [&](){
        if (this->m_db != nullptr)
        {
            try
            {
                this->m_db->write(std::move(rec));
            }
            catch (const std::exception &exc)
            {
                NETSIM_LOG_ERROR << "caught exception while sending records to database.\n"
                                 << exc.what() << "\n";
            }
        }
        //};

        //return std::thread(write_to_db); <-- use this later for asynchronous calls
        //auto thr = std::thread(write_to_db);
        //thr.join();
        //return thr;
    }


    std::thread WriteToDatabase(const stringMap_t &values) const;

    // TODO: This whole idea of asynchronous calls is not working yet, because
    // the underlying Influxdb-cxx library is not capable of handling
    // asynchronous calls to libcurl properly. In future releases, we will
    // switch to a library supporting asynchronous API calls,
    // e.g cpr(https://github.com/libcpr/cpr), which is capable of handling
    // asynchronous libcurl calls.

    /**
     * @brief Fetch database entries with a given label
     *
     * This function fetches database entries that are labelled by a given
     * label, e.g. it executes the database query command:
     * "SELECT * FROM label"
     *
     * @param label the label of database entries to be fetched
     * @return std::vector<influxdb::Point>
     */
    std::vector<influxdb::Point> GetDatabaseEntries(std::string_view label) const
    {
        std::string db_cmd = "SELECT * FROM ";
        db_cmd += label;
        return this->Query(db_cmd);
    }

    /**
     * @brief Send an arbitrary command (query) to the database
     *
     * @param cmd command to send
     * @return std::vector<influxdb::Point> list of influxdb points representing
     *         the response from the database
     */
    std::vector<influxdb::Point> Query(const std::string &cmd) const
    {
        std::vector<influxdb::Point> results;
        if (this->m_db != nullptr)
        {
            results = this->m_db->query(cmd);
        }

        return results;
    }

private:
    std::string m_db_url;
    std::unique_ptr<influxdb::InfluxDB> m_db = nullptr;
};


#endif // include guard _DATABASE_HANDLER_HPP_

cmake_minimum_required(VERSION 3.15.5)

option(LINK_CONTROLLER_CPP_TESTS "Do we want to build the CPP tests" OFF)

# we want to generate clang compilation database
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# set C++ standard if not set from the cmd line
if(NOT CMAKE_CXX_STANDARD)
    set(CMAKE_CXX_STANDARD 20)
endif()
message(STATUS "Using C++ standard ${CMAKE_CXX_STANDARD}")

# set build type to release if not set from the cmd line,
# and force aggressive optimizations (-O3)
if(NOT CMAKE_BUILD_TYPE)
    set(
        CMAKE_BUILD_TYPE "Release" CACHE STRING
        "This build type were defined in CMakeLists.txt as fallback in case
        CMAKE_BUILD_TYPE is not defined on the cmd line"
        FORCE
    )
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -O3")
endif()
message(STATUS "Using Cmake build type ${CMAKE_BUILD_TYPE}")

set(APP_NAME "link_controller")

# function(get_link_controller_version)
if(LINK_CONTROLLER_VERSION AND LINK_CONTROLLER_VERSION MATCHES "^([0-9]+)\\.([0-9]+)\\.([0-9]+)(.*)?$")
    set(APP_VERSION ${LINK_CONTROLLER_VERSION})
else()
    set(APP_VERSION "0.0.0")
    #find_package(Git)
    #if(NOT Git_FOUND)
    #    set(APP_VERSION "0.0.0")
    #    message(WARNING "Git not found")
    #else()
    #    execute_process(
    #        COMMAND ${GIT_EXECUTABLE} describe --tags --always --abbrev=0
    #        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
    #        OUTPUT_VARIABLE GIT_LATEST_TAG
    #        OUTPUT_STRIP_TRAILING_WHITESPACE
    #        RESULT_VARIABLE GIT_RESULT
    #    )
    #    execute_process(
    #        COMMAND ${GIT_EXECUTABLE} rev-parse HEAD
    #        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
    #        OUTPUT_VARIABLE GIT_COMMIT_HASH
    #        OUTPUT_STRIP_TRAILING_WHITESPACE
    #    )
    #    string(TIMESTAMP TODAY)
    #    if(GIT_RESULT EQUAL 0)
    #        set(APP_VERSION ${GIT_LATEST_TAG}.${GIT_COMMIT_HASH})
    #    else()
    #        set(APP_VERSION "0.0.0")
    #        message(WARNING "Failed to get git hash/tag")
    #    endif()
    #endif()
endif()

message(STATUS "Using link_controller version ${APP_VERSION}")

project(
    ${APP_NAME}
    VERSION ${APP_VERSION}
    DESCRIPTION "This project implements all link management capabilities like \
    changing link status(link up/down), updating and monitoring link characteristics"
)

# =================== Prohibit in-source builds ================================
if(PROJECT_SOURCE_DIR STREQUAL PROJECT_BINARY_DIR)
    message(FATAL_ERROR "In-source builds are not allowed. Create a build \
    folder and run cmake from there."
    )
endif()

# =================== Static analysis : Compiler Warnings =====================
# COMPILER_WARNING_BASIC: a reasonable set of warnings: should be always used
# COMPILER_WARNING_EXTENDED: an extended set of warnings.
#   This can be too much, carefully check if all required
# COMPILER_WARNING_STRICT: only contains '-Werror' which treat warning as error
set(
    COMPILER_WARNING_BASIC
    -Wall -Wextra -Wshadow -Wnon-virtual-dtor -pedantic
)
set(
    COMPILER_WARNING_EXTENDED
    -Wold-style-cast -Wcast-align -Wunused -Woverloaded-virtual -Wpedantic
    -Wconversion -Wsign-conversion -Wmisleading-indentation
    -Wduplicated-cond -Wduplicated-branches -Wlogical-op -Wnull-dereference
    -Wuseless-cast -Wdouble-promotion -Wformat=2
)
set(COMPILER_WARNING_STRICT -Werror)

add_compile_options(${COMPILER_WARNING_BASIC} ${COMPILER_WARNING_EXTENDED})

configure_file(
    "${PROJECT_SOURCE_DIR}/include/config.hpp.in"
    "${PROJECT_BINARY_DIR}/include/config.hpp"
)

# ========================== Source code and config files ========================
set(
    LINK_CTRLER_SRC
    "main.cpp" "api.cpp" "dlep_client_impl.cpp" "tc_flow_manager.cpp"
    "bridge_utils.cpp" "dlep_emulator.cpp" "logging.cpp" "system_command.cpp"
    "types.cpp" "database_handler.cpp" "link_monitoring.cpp"
)
list(TRANSFORM LINK_CTRLER_SRC PREPEND "${PROJECT_SOURCE_DIR}/src/")

file(GLOB_RECURSE CONFIGS "${PROJECT_SOURCE_DIR}/resources")

include_directories(
    BEFORE "${PROJECT_SOURCE_DIR}/include" "${PROJECT_BINARY_DIR}/include"
)

# =================== TARGET: executable link_controller ========================
add_executable(${APP_NAME} ${LINK_CTRLER_SRC} ${CONFIGS})

find_package(LibXml2 REQUIRED)
target_include_directories(${APP_NAME} PRIVATE ${LIBXML2_INCLUDE_DIR})

#set(Boost_USE_STATIC_LIBS ON)
find_package(InfluxDB 0.7.1 REQUIRED)
find_package(Boost 1.71 REQUIRED COMPONENTS system thread program_options log)
target_include_directories(${APP_NAME} PRIVATE ${Boost_INCLUDE_DIRS})

find_package(nlohmann_json 3.2.0 REQUIRED)
target_include_directories(${APP_NAME} PRIVATE ${nlohmann_json_INCLUDE_DIRS})

find_package(Threads REQUIRED)
if(Threads_FOUND)
    set(THREADS_LINKER_FLAGS Threads::Threads)
else()
    message(WARNING "No thread library found! Falling back to Posix thread")
    set(THREADS_LINKER_FLAGS pthread)
endif()

set(
    BOOST_COMPILE_DEFS
    BOOST_INCREASE_VARIANT_TYPES -DBOOST_LOG_DYN_LINK
    -DBOOST_MPL_CFG_NO_PREPROCESSED_HEADERS -DBOOST_MPL_LIMIT_LIST_SIZE=30
    -DBOOST_MPL_LIMIT_VECTOR_SIZE=30 -DBOOST_LOG_USE_NATIVE_SYSLOG
)
target_compile_definitions(${APP_NAME} PRIVATE ${BOOST_COMPILE_DEFS})

target_link_libraries(
    ${APP_NAME} PUBLIC served dlep ${THREADS_LINKER_FLAGS} InfluxData::InfluxDB
    ${LIBXML2_LIBRARIES} ${Boost_LIBRARIES} ${PROTOBUF_LIBRARIES}
)

#======================================== Install ================================
install(TARGETS ${APP_NAME} DESTINATION bin)

set(CONFIG_INSTALL_DIR etc/netsim/link_controller)
install(
    DIRECTORY "resources/dlep"
    DESTINATION ${CONFIG_INSTALL_DIR} COMPONENT config
)


# =================================== TARGET: Testing ============================
if(LINK_CONTROLLER_CPP_TESTS)
    enable_testing()
    find_package(GTest REQUIRED)

    # Google test requires a threads library to works properly
    # If cmake fails to find a thread library, then we assume that the system
    # has some thread support using posix thread(pthread)

    add_executable(
        test_link_monitor
        "${PROJECT_SOURCE_DIR}/tests/test_link_monitoring.cpp"
        "${PROJECT_SOURCE_DIR}/src/link_monitoring.cpp"
        "${PROJECT_SOURCE_DIR}/src/database_handler.cpp"
    )
    target_include_directories(test_link_monitor PRIVATE ${GTEST_INCLUDE_DIRS})
    target_compile_definitions(test_link_monitor PRIVATE ${BOOST_COMPILE_DEFS})
    target_link_libraries(
        test_link_monitor PRIVATE
        ${GTEST_LIBRARIES} ${GTEST_MAIN_LIBRARIES} InfluxData::InfluxDB
        ${THREADS_LINKER_FLAGS} ${Boost_LIBRARIES}
    )
    add_test(
        NAME "Test_link_monitoring"
        COMMAND test_link_monitor
        ARGS --gtest_color=yes
    )

    add_executable(
        test_database_handler
        "${PROJECT_SOURCE_DIR}/tests/test_database_handler.cpp"
        "${PROJECT_SOURCE_DIR}/src/database_handler.cpp"
    )
    target_include_directories(test_database_handler PRIVATE ${GTEST_INCLUDE_DIRS})
    target_compile_definitions(test_database_handler PRIVATE ${BOOST_COMPILE_DEFS})
    target_link_libraries(
        test_database_handler PRIVATE
        ${GTEST_LIBRARIES} ${GTEST_MAIN_LIBRARIES} InfluxData::InfluxDB
        ${THREADS_LINKER_FLAGS} ${Boost_LIBRARIES}
    )
    add_test(
        NAME "Test_database_handler"
        COMMAND test_database_handler
        ARGS --gtest_color=yes
    )

    message(STATUS "Enabled testing with Google Test")
endif()

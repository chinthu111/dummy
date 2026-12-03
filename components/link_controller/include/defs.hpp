#ifndef DEFS_HPP_
#define DEFS_HPP_

#if !defined(USE_NAMESPACES)
#define USE_NAMESPACES

    #define BEGIN_NAMESPACE_MONITORING namespace monitoring {
    #define NAMESPACE_MONITORING monitoring::
    #define END_NAMESPACE_MONITORING }

    #define BEGIN_NAMESPACE_IPTABLES namespace iptables {
    #define END_NAMESPACE_IPTABLES }

    #define BEGIN_NAMESPACE_LIBC namespace libc {
    #define END_NAMESPACE_LIBC }

#else

    #define BEGIN_NAMESPACE_MONITORING
    #define NAMESPACE_MONITORING
    #define END_NAMESPACE_MONITORING

    #define BEGIN_NAMESPACE_IPTABLES
    #define END_NAMESPACE_IPTABLES

    #define BEGIN_NAMESPACE_LIBC
    #define END_NAMESPACE_LIBC

#endif // USE_NAMESPACES

#endif // include guard DEFS_HPP_

The Per-Service Sizing Table is used to quantify how much hardware each service actually needs (CPU, memory, disk, network, GPU) based on real measurements, so you can:

Right-size resource requests and limits in Kubernetes (no over- or under-allocation).

Estimate total cluster capacity — how many services or replicas fit per node.

Support scaling and performance planning — knowing when to add nodes or GPUs.

Provide traceable benchmark evidence for defense/avionics performance validation.

In short: it converts observed runtime metrics → into accurate resource requirements for each deployed

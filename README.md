1. Host Platform Switches – High-Level Plan
Phase	Key Activities	Key Risks
1. Backup & Assessment	- Backup configs from old switches
- Verify MLAG consistency
- Collect topology & interface mapping	- Missing/incorrect configs
- MLAG mismatch not detected
2. Transformation / Design	- Convert old config → new switch config
- Adapt interface mapping
- Validate EOS compatibility	- Wrong config transformation
- Feature incompatibility
3. Pre-Deployment (Preparation)	- Pre-configure new switches
- Setup MLAG (peer link)
- Validate offline	- MLAG not forming
- Misconfiguration before go-live
4. Deployment (Migration)	- Move cables gradually
- Keep traffic running
- Replace one switch at a time	- Traffic outage
- Wrong cable mapping
5. Verification & Testing	- Check MLAG status
- Validate connectivity
- Perform failover tests	- Hidden instability
- Failover not working
6. Decommissioning	- Power off old switches
- Remove from rack	- Premature removal causing outage
🖥️ 2. Host Platform Servers – High-Level Plan
Phase	Key Activities	Key Risks
1. Environment Setup	- Build TMP MD2 cluster (TS7–TS12)
- Install servers (Airbus)
- Configure base networking	- Incorrect setup
- Network misalignment
2. Integration (MD1 ↔ MD2)	- Connect MD1 & MD2
- Configure OAM & oVirt
- Setup VXLAN tunnel	- Connectivity issues
- Management network failure
3. Data & Config Migration	- Copy data/config from MD1
- Freeze source system
- Prepare migration scripts	- Data inconsistency
- Incomplete transfer
4. VNF Preparation	- Create VNFs in MD2 (not active)
- Validate configs	- VNF incompatibility
- Missing dependencies
5. VNF Migration (Cutover)	- Stop VNF in MD1
- Start in MD2
- Recover traffic
- Repeat per VNF	- Traffic loss
- VNF fails to start
6. Final Cluster Setup	- Build final MD2 cluster (TS1–TS6)
- Merge with TMP cluster	- Cluster misconfiguration
7. Final Migration (TMP → Final)	- Move VNFs to final cluster
- Ensure minimal downtime (DXT no outage)	- Critical VNF downtime (DXT risk)
8. Decommissioning	- Shutdown MD1 servers
- Remove TMP cluster	- Residual dependencies
- Service impact

has consistently expanded his impact from a junior developer into a key contributor across the ISD software lifecycle. He plays a central role in designing and developing ISD, enabling its integration with multiple systems and ensuring reliability through thorough testing. His work has helped transform ISD into a reusable, scalable component supporting multiple business areas. Ahmed demonstrates strong ownership, technical growth, and cross-functional collaboration, making him well-positioned for promotion.

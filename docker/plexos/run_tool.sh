#!/bin/bash
# Executed by the Nomad raw_exec task rendered from
# config/inputFiles/nomad_job_template.json.
# scenario_commander appends two arguments: <tool command> <log file>.
set -u
cmd="${1:?tool command missing}"
logfile="${2:?log file missing}"
mkdir -p "$(dirname "${logfile}")"
echo "[$(date -Is)] $(hostname): ${cmd}" >> "${logfile}"
exec bash -c "${cmd}" >> "${logfile}" 2>&1

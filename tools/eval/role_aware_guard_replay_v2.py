"""New report version for metric consistency; never overwrite v1 experiment."""
from pathlib import Path
from tools.eval import role_aware_guard_replay as replay
from traffic_rag.runtime import role_aware_numeric_guard_v2 as implementation
from traffic_rag.runtime import role_aware_numeric_guard as provenance

# The replay needs the shared numeric code and digest utility, not extra changes.
implementation.NUMBER_CODE=provenance.NUMBER_CODE
replay.guard=implementation
replay.ROOT=Path('reports/role-aware-guard-v1/replay90-v2')

if __name__=='__main__':replay.main()

# Frozen299 dataset-contract audit

Terminal gate: `STOP_NOT_MET_DATASET_CONTRACT`.

The frozen Silver draft is byte-pinned and its historical pair-384 evidence is
visible, but it is not a train split. Joining all 299 positive chunks against
the current P1 split authority yields only **58 TRAIN**, **211 Gold-blocked**
and **30 quarantine** rows. Of the 58 eligible positives, only **28** retain at
least two verified negatives whose candidate chunks also belong to TRAIN.

There is no independent validation query artifact, no independent test query
artifact, and no unfine-tuned baseline bound to those splits under the same
protocol. The split manifest itself is healthy: all 104 pinned Gold/registry
inputs reproduce, so the failure is dataset readiness rather than registry
integrity.

Next action: retain the 58 eligible positives as a source pool, complete
negative coverage, create independent validation/test query editions, and run
the same-protocol baseline. Do not send frozen299 directly to Colab training.

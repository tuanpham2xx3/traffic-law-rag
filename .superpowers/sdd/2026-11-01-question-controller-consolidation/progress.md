# SDD ledger — plan: docs/superpowers/plans/2026-11-01-question-controller-consolidation.md

Workspace: `C:\PROJECT\GP-question-controller-pilot5` (`wip/question-controller-pilot5`). Source checkout has unrelated dirty files; implementation stays isolated here. Provider calls: 0. Gold/test question text: unopened.

Pre-flight: Task 1 registry feeds Tasks 2–5; the parent question rows, 613-unit ledger, V72, split decisions, protected audit, and source corpus are read-only inputs. Task 3 derivative feeds Task 4; Task 4 rows feed Task 5. No shared-interface conflicts found beyond these explicit dependencies.

Ruling: The plan's `b02-a-030` appendix rebind is correct despite the merged row claiming `Điều 29`: the source quote is on physical PDF page 17, and page image inspection confirms it is Phụ lục I, Ghi chú 1. Rebind only in the derivative and keep old parent immutable.

Ruling: “Đạt yêu cầu for train” means each pilot row must satisfy source, unit, labels, ≤384 pair visibility, exact split, and protected-scope gates. `train_admitted` stays false until the authoritative 100-row controller is published; do not claim actual dataset admission at pilot stage.

Task 1: in_progress — registry module/tests pass locally; source registry artifact and task receipt still need to be created and verified.
Task 1: complete (commits afa5072..de69e3e, tests: py -3.12 -m pytest tests/test_question_controller_v2_registry.py -q → 4 passed in 0.31s)
Task 2: complete (commits de69e3e..501d299, tests: py -3.12 -m pytest tests/test_question_controller_v2_contract.py -q → 6 passed in 0.22s)
Task 3: complete (commits 501d299..b471749, tests: py -3.12 -m pytest tests/test_question_controller_v2_units.py -q → 5 passed in 0.25s)
Task 4: complete (commits b471749..91e0274, tests: py -3.12 -m pytest tests/test_question_controller_v2_migrate.py -q → 3 passed in 3.99s)

Task 5: complete (pilot5-v1; source_valid=5/5, gate_valid=5/5, train_admitted=0/5 pending authoritative 100-row controller; 24 combined tests pass; provider calls 0; Gold/test text unopened). Acceptance: `py -3.12 -m pytest tests/test_question_controller_v2_registry.py tests/test_question_controller_v2_contract.py tests/test_question_controller_v2_units.py tests/test_question_controller_v2_migrate.py tests/test_question_controller_v2_admission.py tests/test_question_controller_v2_pilot5.py -q` ? 24 passed; `py -3.12 -m tools.data.run_question_controller_pilot5` ? `PILOT_5_OF_5_PRECONTROLLER_GATES_VALID`.

User-directed admission checkpoint: published `current-merged100-r1`; 5 pilot questions are TRAIN-admitted, 95 remain blocked as unreviewed in this controller revision. Export: 25 pairs (5 positive, 20 negative), max 190/384 tokens. Read-only verifier passed; registry has exactly one current controller. Provider calls 0; Gold/test text unopened. This completes the immediate pilot-admission request, not the full semantic revalidation of the other 95 merged100 rows and not model training.

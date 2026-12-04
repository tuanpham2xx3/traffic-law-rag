from types import SimpleNamespace

from tools.eval.train431_anchored import CONFIG, select


def test_coverage_loss_cannot_be_promoted():
    seen = []
    def choose(base, candidates):
        seen.extend(candidates)
        return {'decision': 'RETAIN_BASELINE', 'eligible': []}
    result = select(SimpleNamespace(choose_validation_winner=choose),
                    {'macro': {'all_fact_coverage10': 1.0}},
                    [{'metrics': {'macro': {'all_fact_coverage10': 68/70}}}])
    assert seen == []
    assert result['decision'] == 'RETAIN_BASELINE_FINAL'
    assert result['test_open_authorized'] is False


def test_validation_winner_still_requires_separate_test_handoff():
    core = SimpleNamespace(choose_validation_winner=lambda *args: {'decision': 'SELECT_VALIDATION_WINNER'})
    result = select(core, {'macro': {'all_fact_coverage10': 1.0}},
                    [{'metrics': {'macro': {'all_fact_coverage10': 1.0}}}])
    assert result['decision'] == 'SELECT_VALIDATION_WINNER'
    assert result['test_open_authorized'] is False
    assert CONFIG['epochs'] == 2
    assert CONFIG['anchoring_weight'] == 0.1

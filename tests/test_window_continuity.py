"""Scientific continuity regressions; synthetic fixtures only."""
import pytest

from driftguard.pipeline.release import events_from_windows, protocol, score_policy


def row(w, eligible=True, fired=True, low=True):
    return {
        "window": w, "start_rel_s": w * 604800, "end_rel_s": (w + 1) * 604800,
        "eligible": eligible, "actual_metric": .5 if low else .95,
        "fired": {"statistical": fired},
    }


def test_missing_week_breaks_degradation_and_alert_episode():
    cfg = protocol()
    rows = [row(1), row(3)]
    assert events_from_windows(rows, .9, cfg) == []
    assert score_policy(rows, [], "statistical", cfg)["episodes"] == 2


def test_contiguous_low_windows_confirm_exactly_one_event():
    cfg = protocol()
    rows = [row(1), row(2), row(3), row(4)]
    events = events_from_windows(rows, .9, cfg)
    assert len(events) == 1
    assert events[0]["start_rel_s"] == rows[0]["start_rel_s"]
    assert score_policy(rows, events, "statistical", cfg)["episodes"] == 1


def test_ineligible_window_breaks_continuity():
    cfg = protocol()
    rows = [row(1), row(2, eligible=False), row(3)]
    assert events_from_windows(rows, .9, cfg) == []
    assert score_policy(rows, [], "statistical", cfg)["episodes"] == 2


@pytest.mark.parametrize("indices", [(1, 1), (2, 1)])
def test_duplicate_or_unordered_windows_rejected(indices):
    cfg = protocol()
    rows = [row(w) for w in indices]
    with pytest.raises(ValueError, match="strictly increasing"):
        events_from_windows(rows, .9, cfg)
    with pytest.raises(ValueError, match="strictly increasing"):
        score_policy(rows, [], "statistical", cfg)

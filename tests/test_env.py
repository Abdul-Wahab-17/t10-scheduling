from t10 import env


def test_collect_has_required_fields():
    info = env.collect()
    for key in ("cpu_model", "sibling_pairs", "governor", "python", "packages"):
        assert key in info
    assert info["python"]


def test_controlled_reports_problems_for_bad_state():
    bad = {"ac_online": False, "governor": "powersave", "turbo_disabled": False}
    assert len(env.controlled(bad)) == 3


def test_controlled_passes_for_good_state():
    good = {"ac_online": True, "governor": "performance", "turbo_disabled": True}
    assert env.controlled(good) == []

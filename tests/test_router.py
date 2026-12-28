from qe_agent.router import choose_tier, escalate, normalize, score


def test_normalize_matches_step_and_expression():
    assert normalize('Given the user opens the "Login" page') == normalize("the user opens the {string} page")
    assert normalize('Then the error message "x" is shown') == normalize('^the error message \\"([^\\"]*)\\" is shown$')
    assert normalize("And at least 3 cards are visible") == normalize("at least {int} cards are visible")


def test_tiers(demo_cfg):
    assert choose_tier(3, demo_cfg) == "light"
    assert choose_tier(15, demo_cfg) == "standard"
    assert choose_tier(40, demo_cfg) == "heavy"
    assert escalate("light") == "standard" and escalate("heavy") is None


def test_score_counts_reuse():
    req = {"test_scenarios": [{"name": "a", "steps": ['Given the user opens the "Login" page',
                                                       'When the user does something new']}],
           "pages": ["Login"]}
    index = {"existing_steps": ["the user opens the {string} page"], "page_objects": ["LoginPage"]}
    total, d = score(req, index)
    assert d["reused_steps"] == 1 and len(d["new_steps"]) == 1 and d["new_pages"] == []
    assert total == 1 + 2 + 1

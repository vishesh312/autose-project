import pytest

from parbench import prompts
from parbench.strategies import StrategySpec, parse_groups


def test_parse_groups_basic():
    assert parse_groups('```json\n{"groups": [["f4"], ["f1"]]}\n```', [1, 4]) == [[4], [1]]


def test_parse_groups_one_group_and_order():
    assert parse_groups('{"groups": [["f4", "f1"]]}', [1, 4]) == [[1, 4]]


def test_parse_groups_missing_and_duplicate():
    assert parse_groups('{"groups": [["f1", "f2"], ["f2"]]}', [1, 2, 3]) == [[1, 2], [3]]


def test_parse_groups_takes_last_valid_block():
    text = 'draft {"groups": [["f1"]]} ...\n```json\n{"groups": [["f1"], ["f2"]]}\n```'
    assert parse_groups(text, [1, 2]) == [[1], [2]]


@pytest.mark.parametrize("bad", ["no json", '{"tasks": []}', '{"groups": [["f9"]]}'])
def test_parse_groups_invalid(bad):
    with pytest.raises(ValueError):
        parse_groups(bad, [1, 2])


def test_spec_parse():
    s = StrategySpec.parse("S3@split")
    assert (s.id, s.template) == ("S3", "split")


def test_prompt_templates_render_without_placeholders():
    class F:
        def __init__(self, fid):
            self.fid, self.description = fid, f"do thing {fid}"
    fs = [F(1), F(2)]
    for text in (prompts.s3_split(fs, repo="/r"),
                 prompts.multi_task(fs, "s3_lead", repo="/r"), prompts.multi_task(fs, "s3_assisted", repo="/r"),
                 prompts.multi_task(fs, "s3_force", repo="/r"),
                 prompts.merge_agent(fs, [("b1", "diff --git a/x b/x\n"), ("b2", "x" * 70000)], repo="/r")):
        assert "${" not in text
    m = prompts.merge_agent(fs, [("b1", "d\n"), ("b2", "x" * 70000)], repo="/r", max_chars=100)
    assert "git diff HEAD b2" in m



def test_parse_contract_plan_and_brief():
    from parbench.strategies import parse_contract_plan
    text = ('```json\n{"contracts": "f1 adds helper x() in a.py", "branches": [{"tasks": ["f2"], "instructions": "use x()"},'
            ' {"tasks": ["f1"], "instructions": "add x()"}]}\n```')
    contracts, br = parse_contract_plan(text, [1, 2, 3])
    assert contracts.startswith("f1 adds") and br == [([2], "use x()"), ([1], "add x()"), ([3], "")]
    b = prompts.s3_brief(contracts, "use x()", [([1], "add x()")])
    assert "Contracts" in b and "f1: add x()" in b
    with pytest.raises(ValueError):
        parse_contract_plan('{"groups": []}', [1])
    assert "${" not in prompts.s3_contracts([type("F", (), {"fid": 1, "description": "d"})()], repo="/r")

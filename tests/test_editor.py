"""Generated personalization cannot modify any source attribution."""
import copy
import unittest
from unittest.mock import Mock

from visiontree.editor import refine, violations
from visiontree.net import Unavailable


class EditorTest(unittest.TestCase):
    def setUp(self):
        self.method = dict(name="主题", fit="符合条件", principle="依次处理", switch="不够就暂停",
                           path={"start": "先收集五份记录。", "choose": "比较。", "finish": "交回。"},
                           example="假如……", primary="D1",
                           steps=[dict(action="原文做法", result="应用", title="一步", refs=["D1.1"])])
        self.agent = dict(goal="目标", input="授权记录", action="核查", decision="由你选择", check="逐项比对",
                          stop="授权不明就停", output=["清单"], references=["D1.1"],
                          first_output={"name": "交回物", "fields": ["目标", "证据"]})
        self.model = Mock()

    def test_unrequested_threshold_and_internal_reference(self):
        self.assertTrue(violations({"plan": "比较3至5篇资料。"}, []))
        self.assertTrue(violations({"plan": "去看 D1.27。"}, []))
        self.assertFalse(violations({"plan": "在三天内交付"}, ["三天内交付"]))

    def test_revision_is_limited_to_personalized_fields(self):
        self.model.ask.return_value = {"revisions": [
            {"field": "start", "value": "按手头材料整理。"}, {"field": "steps", "value": "delete"},
            {"field": "example", "value": "示例中不应出现具体数字。"},
            {"field": "primary", "value": "D2"}, {"field": "references", "value": "D2.1"},
            {"field": "steps.0.action", "value": "假话"}, {"field": "apply.0", "value": "核对位置"}]}
        refine(self.model, ["要整理现有材料"], {}, self.method, self.agent)
        self.assertEqual(self.method["path"]["start"], "按手头材料整理。")
        self.assertEqual(self.method["path"]["finish"], "交回。")
        self.assertEqual(self.method["example"], "假如……")
        self.assertEqual(self.method["steps"][0]["result"], "核对位置")
        self.assertEqual(self.method["steps"][0]["action"], "原文做法")
        self.assertEqual(self.method["primary"], "D1")
        self.assertEqual(self.agent["references"], ["D1.1"])

    def test_bounded_rejection_never_partially_writes(self):
        before = copy.deepcopy(self.method)
        self.model.ask.return_value = {"revisions": [{"field": "name", "value": "变化"}]}
        with self.assertRaisesRegex(Unavailable, "unreliable_application"):
            refine(self.model, ["要整理现有材料"], {}, self.method, self.agent)
        self.assertEqual(self.model.ask.call_count, 2)
        self.assertEqual(self.method, before)

    def test_repair_receives_only_the_remaining_problem(self):
        self.model.ask.side_effect = [
            {"revisions": [{"field": "finish", "value": "改做其他交付。"}]},
            {"r0": "核实手头记录。"}]
        refine(self.model, ["要整理现有材料"], {}, self.method, self.agent)
        self.assertEqual(self.method["path"]["start"], "核实手头记录。")
        self.assertEqual(self.method["path"]["finish"], "交回。")
        self.assertEqual(list(self.model.ask.call_args.args[1]), ["r0"])
        self.assertNotIn("原文做法", str(self.model.ask.call_args.args[1]))

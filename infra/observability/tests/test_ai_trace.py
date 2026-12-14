import unittest

from ai_trace import complete


class TraceChains(unittest.TestCase):
    def test_requires_dispatch_link_and_both_match_stages(self):
        root = {"name": "dispatch", "spanId": "a", "links": [{}]}
        events = [
            ("core-dispatcher", root),
            (
                "worker-match",
                {
                    "name": "match",
                    "spanId": "b",
                    "parentSpanId": "a",
                    "startTimeUnixNano": "2",
                },
            ),
            ("worker-match", {"name": "retrieve", "spanId": "c", "parentSpanId": "b"}),
            ("worker-match", {"name": "decision", "spanId": "d", "parentSpanId": "b"}),
        ]
        self.assertTrue(complete(events, "worker-match", "match", 1))
        self.assertFalse(complete(events[:-1], "worker-match", "match", 1))
        self.assertFalse(complete(events, "worker-match", "match", 3))
        root["links"] = []
        self.assertFalse(complete(events, "worker-match", "match", 1))

    def test_copilot_requires_core_callback_for_a_tool(self):
        events = [
            ("core-api", {"name": "request", "spanId": "a"}),
            (
                "ai-api",
                {
                    "name": "copilot",
                    "spanId": "b",
                    "parentSpanId": "a",
                    "startTimeUnixNano": "2",
                },
            ),
            ("ai-api", {"name": "tool", "spanId": "c", "parentSpanId": "b"}),
            ("core-api", {"name": "request", "spanId": "d", "parentSpanId": "c"}),
        ]
        self.assertTrue(complete(events, "ai-api", "copilot", 1))
        self.assertFalse(complete(events[:-1], "ai-api", "copilot", 1))

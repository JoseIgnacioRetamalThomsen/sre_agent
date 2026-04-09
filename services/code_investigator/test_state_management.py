import unittest
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from services.code_investigator.main import (
    InvestigatorState,
    append_and_deduplicate,
    should_continue
)

class TestGraphStateManagement(unittest.TestCase):

    def test_state_reducer_merges_and_deduplicates(self):
        """Verify that the state reducers correctly handle list merging."""
        existing = ["finding_1"]
        new = ["finding_1", "finding_2"]
        result = append_and_deduplicate(existing, new)
        self.assertEqual(sorted(result), ["finding_1", "finding_2"])

    def test_graph_turn_increment_logic(self):
        """Verify that turn_count transitions correctly affect should_continue."""
        state: InvestigatorState = {
            "turn_count": 9,
            "questions_to_resolve": ["Some question"],
            "messages": [HumanMessage(content="test")],
            "status": "IN_PROGRESS"
        }
        # Turn 9, no tool calls, questions remain -> agent
        self.assertEqual(should_continue(state), "agent")
        
        state["turn_count"] = 10
        # Turn 10 triggers recovery
        self.assertEqual(should_continue(state), "recovery")

    def test_graph_completion_logic(self):
        """Verify that resolving all questions moves to the 'plan' state."""
        state: InvestigatorState = {
            "turn_count": 5,
            "questions_to_resolve": [],
            "messages": [HumanMessage(content="test")],
            "status": "IN_PROGRESS"
        }
        self.assertEqual(should_continue(state), "plan")

    def test_graph_tool_branch_logic(self):
        """Verify that AIMessage with tool_calls triggers the 'tools' branch."""
        from langchain_core.messages import AIMessage
        
        state: InvestigatorState = {
            "turn_count": 5,
            "questions_to_resolve": ["What?"],
            "messages": [AIMessage(content="", tool_calls=[{"name": "grep_search", "args": {"pattern": "test"}, "id": "1"}])],
            "status": "IN_PROGRESS"
        }
        self.assertEqual(should_continue(state), "tools")

if __name__ == "__main__":
    unittest.main()

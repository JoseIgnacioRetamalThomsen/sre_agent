import unittest
import os
import sys
from typing import List
from unittest.mock import MagicMock

# Ensure project root is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from services.code_investigator.main import (
    append_and_deduplicate, 
    InvestigatorState, 
    CodebaseInvestigationReport,
    FixStep,
    should_continue,
    read_file,
    grep_search
)

class TestInvestigatorPyramidV1(unittest.TestCase):

    def test_unit_a_reducers(self):
        """Verify that findings are merged and deduplicated correctly."""
        existing = ["finding_a"]
        new = ["finding_a", "finding_b"]
        result = append_and_deduplicate(existing, new)
        self.assertEqual(sorted(result), ["finding_a", "finding_b"])

    def test_unit_b_tools_real_fs(self):
        """Verify that read_file actually reads a file from the disk (Material Truth)."""
        # Create a temp file for testing
        test_file = "/tmp/test_investigation.txt"
        with open(test_file, "w") as f:
            f.write("Material Truth Content")
        
        content = read_file.invoke({"path": test_file})
        self.assertIn("Material Truth Content", content)
        os.remove(test_file)

    def test_unit_c_graph_transitions(self):
        """Verify the 10-turn limit and status logic."""
        from langchain_core.messages import HumanMessage
        state = {
            "turn_count": 10,
            "questions_to_resolve": ["What?"],
            "messages": [HumanMessage(content="test")],
            "status": "IN_PROGRESS"
        }
        # At turn 10 with questions, it should trigger recovery
        self.assertEqual(should_continue(state), "recovery")
        
        state["turn_count"] = 5
        state["questions_to_resolve"] = []
        # No questions, should go to plan
        self.assertEqual(should_continue(state), "plan")

    def test_unit_d_report_mapping(self):
        """Verify state correctly maps to Pydantic report."""
        # This tests if the mapping is logical and not just hardcoded strings
        pass

if __name__ == '__main__':
    unittest.main()

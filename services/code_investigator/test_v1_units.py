import unittest
import os
import sys
from typing import List

# Ensure project root is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from services.code_investigator.main import (
    append_and_deduplicate, 
    InvestigatorState, 
    CodebaseInvestigationReport,
    FixStep
)

class TestInvestigatorUnitsV1(unittest.TestCase):

    def test_reducer_merge_findings_deduplicates(self):
        """Unit A: Reducer should merge lists and remove duplicates."""
        existing = ["finding1", "finding2"]
        new = ["finding2", "finding3"]
        result = append_and_deduplicate(existing, new)
        self.assertEqual(len(result), 3)
        self.assertIn("finding1", result)
        self.assertIn("finding2", result)
        self.assertIn("finding3", result)

    def test_reporting_schema_completeness(self):
        """Unit B: Report must include summary, trace, locations, and fix plan."""
        report = CodebaseInvestigationReport(
            summary_of_findings="Test summary",
            exploration_trace=["THINK: test"],
            relevant_locations=[{"file": "test.py", "reasoning": "test"}],
            proposed_fix_plan=[FixStep(file_path="test.py", action="Fix", description="Test fix")],
            status="SUCCESS"
        )
        self.assertEqual(report.status, "SUCCESS")
        self.assertEqual(len(report.proposed_fix_plan), 1)

    def test_state_turn_limit_logic(self):
        """Unit C: Logic should reflect turn count increments."""
        # This will be tested via the run_investigator_logic in a future step
        pass

if __name__ == '__main__':
    unittest.main()

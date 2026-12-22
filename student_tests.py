"""Student unit tests for Project 2 (8 independent unittest cases)."""
import copy
import unittest
from unittest.mock import patch

import submission as s


def _make_base_instance(
        num_slots=3,
        rooms=None,
        exams=None,
        instructors=None,
        original_schedule=None,
        closures=None,
        min_gaps=None,
        precedence=None,
):
    return {
        "id": "student_case",
        "num_slots": num_slots,
        "rooms": rooms if rooms is not None else [],
        "exams": exams if exams is not None else [],
        "instructors": instructors if instructors is not None else [],
        "original_schedule": original_schedule if original_schedule is not None else {},
        "closures": closures if closures is not None else [],
        "min_gaps": min_gaps if min_gaps is not None else [],
        "precedence": precedence if precedence is not None else [],
    }


class StudentTests(unittest.TestCase):
    # --- 1) Domain restoration and independence ---
    def test_fc_failure_preserves_parent_domains_and_recovers(self):
        instance = _make_base_instance(
            num_slots=4,
            rooms=[
                {"id": "R1", "capacity": 40, "features": [], "available_slots": [1, 2, 3, 4]},
                {"id": "R2", "capacity": 40, "features": [], "available_slots": [1, 2, 3, 4]},
            ],
            instructors=[
                {"id": "P1", "available_slots": [1, 2, 3, 4]},
                {"id": "P2", "available_slots": [1, 2, 3, 4]},
                {"id": "P3", "available_slots": [1, 2, 3, 4]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": ["G1"],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": ["G1"],
                    "required_features": [],
                    "allowed_slots": [1],
                },
                {
                    "id": "C",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P3",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3, 4],
                },
            ],
            original_schedule={"A": [2, "R1"], "B": [1, "R1"], "C": [3, "R2"]},
            precedence=[{"before": "A", "after": "C", "free_slots": 1}],
        )
        parent_domains = s.build_domains(instance)
        snapshot = copy.deepcopy(parent_domains)

        # Assigning A to slot 1 empties B's domain because they share group G1 and B only allows slot 1.
        self.assertIsNone(s.forward_check(instance, {"A": [1, "R1"]}, parent_domains, "A"))
        self.assertEqual(parent_domains, snapshot)

        # bt_fc must undo both [1, "R1"] and [1, "R2"] for A, preserve parent domains,
        # and succeed on [2, "R1"] with C pushed to slot 4 to satisfy precedence A -> C (free_slots=1).
        result = s.solve(instance, "bt_fc", {"max_nodes": 100, "trace": True})
        self.assertEqual(result["status"], "SOLVED")
        self.assertEqual(result["assignment"], {"A": [2, "R1"], "B": [1, "R1"], "C": [4, "R1"]})
        a_undos = [ev for ev in result["trace"] if ev["event"] == "undo" and ev["exam"] == "A"]
        self.assertEqual(len(a_undos), 2)

    def test_fc_returns_independent_copy_without_touching_assigned_exams(self):
        instance = _make_base_instance(
            num_slots=3,
            rooms=[{"id": "R1", "capacity": 50, "features": [], "available_slots": [1, 2, 3]}],
            instructors=[
                {"id": "P1", "available_slots": [1, 2, 3]},
                {"id": "P2", "available_slots": [1, 2, 3]},
                {"id": "P3", "available_slots": [1, 2, 3]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 15,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
                {
                    "id": "B",
                    "students": 15,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
                {
                    "id": "C",
                    "students": 15,
                    "duration": 1,
                    "instructor": "P3",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [2, "R1"], "C": [3, "R1"]},
        )
        domains = s.build_domains(instance)
        # Simulate that A was already assigned earlier with a narrower stored domain.
        domains["A"] = [[1, "R1"], [3, "R1"]]
        before = copy.deepcopy(domains)

        pruned = s.forward_check(instance, {"A": [1, "R1"], "B": [2, "R1"]}, domains, "B")
        self.assertIsNotNone(pruned)
        self.assertEqual(pruned["A"], [[1, "R1"], [3, "R1"]])
        self.assertEqual(pruned["B"], [[2, "R1"]])
        self.assertEqual(pruned["C"], [[1, "R1"], [3, "R1"]])

        # Mutating the returned dict/lists must not alter parent domains.
        pruned["C"][0][0] = 99
        pruned["C"].clear()
        self.assertEqual(domains, before)

    # --- 2) Incremental move evaluation ---
    def test_evaluate_move_creating_room_conflict(self):
        instance = _make_base_instance(
            num_slots=2,
            rooms=[
                {"id": "R1", "capacity": 40, "features": [], "available_slots": [1, 2]},
                {"id": "R2", "capacity": 40, "features": [], "available_slots": [1, 2]},
            ],
            instructors=[
                {"id": "P1", "available_slots": [1, 2]},
                {"id": "P2", "available_slots": [1, 2]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [1, "R2"]},
        )
        state = {"A": [1, "R1"], "B": [1, "R2"]}
        current_metrics = s.evaluate(instance, state)
        self.assertEqual(current_metrics, {"hard_violations": 0, "changed_exams": 0, "cost": 0})

        # Moving B from R2 to R1 creates 1 room conflict and 1 changed exam: (2 + 1) * 1 + 1 = 4.
        expected = {"hard_violations": 1, "changed_exams": 1, "cost": 4}
        with patch.object(s, "pair_conflicts", wraps=s.pair_conflicts) as mock_pc:
            actual = s.evaluate_move(instance, state, "B", [1, "R1"], current_metrics)
            self.assertLessEqual(mock_pc.call_count, 2 * (len(instance["exams"]) - 1))

        self.assertEqual(actual, expected)
        self.assertEqual(actual, s.evaluate(instance, {"A": [1, "R1"], "B": [1, "R1"]}))
        self.assertEqual(state, {"A": [1, "R1"], "B": [1, "R2"]})

    def test_evaluate_move_resolving_conflicts_within_pair_limit(self):
        instance = _make_base_instance(
            num_slots=3,
            rooms=[
                {"id": "R1", "capacity": 40, "features": [], "available_slots": [1, 2, 3]},
                {"id": "R2", "capacity": 40, "features": [], "available_slots": [1, 2, 3]},
            ],
            instructors=[
                {"id": "P1", "available_slots": [1, 2, 3]},
                {"id": "P2", "available_slots": [1, 2, 3]},
                {"id": "P3", "available_slots": [1, 2, 3]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": ["G1"],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": ["G1"],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
                {
                    "id": "C",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P3",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [2, "R1"], "C": [3, "R2"]},
            precedence=[{"before": "A", "after": "B", "free_slots": 0}],
        )
        # B overlaps A in room R1, shares group G1, and violates precedence A -> B.
        state = {"A": [1, "R1"], "B": [1, "R1"], "C": [3, "R2"]}
        state_copy = copy.deepcopy(state)
        current_metrics = s.evaluate(instance, state)
        metrics_copy = dict(current_metrics)
        self.assertEqual(current_metrics, {"hard_violations": 3, "changed_exams": 1, "cost": 13})

        # Moving B back to [2, "R1"] resolves all 3 violations and restores original_schedule.
        with patch.object(s, "pair_conflicts", wraps=s.pair_conflicts) as mock_pc:
            actual = s.evaluate_move(instance, state, "B", [2, "R1"], current_metrics)
            self.assertLessEqual(mock_pc.call_count, 2 * (len(instance["exams"]) - 1))

        expected = {"hard_violations": 0, "changed_exams": 0, "cost": 0}
        self.assertEqual(actual, expected)
        self.assertEqual(actual, s.evaluate(instance, {"A": [1, "R1"], "B": [2, "R1"], "C": [3, "R2"]}))
        self.assertEqual(state, state_copy)
        self.assertEqual(current_metrics, metrics_copy)

    # --- 3) Local search edge cases / stopping reasons ---
    def test_local_search_no_neighbors_with_conflict_stops(self):
        instance = _make_base_instance(
            num_slots=1,
            rooms=[{"id": "R1", "capacity": 50, "features": [], "available_slots": [1]}],
            instructors=[
                {"id": "P1", "available_slots": [1]},
                {"id": "P2", "available_slots": [1]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [1, "R1"]},
        )
        start = {"A": [1, "R1"], "B": [1, "R1"]}
        for method in ("hill_climbing", "simulated_annealing"):
            with self.subTest(method=method):
                result = s.solve(
                    instance,
                    method,
                    {"initial_assignment": start, "max_evaluations": 10},
                )
                self.assertEqual(result["status"], "STOPPED")
                self.assertEqual(result["reason"], "no_neighbors")
                self.assertEqual(result["assignment"], start)
                self.assertEqual(result["metrics"], {"hard_violations": 1, "changed_exams": 0, "cost": 3})
                self.assertEqual(result["stats"]["objective_evaluations"], 1)
                self.assertEqual(result["stats"]["iterations"], 0)

    def test_hill_climbing_stops_on_insufficient_evaluation_budget(self):
        instance = _make_base_instance(
            num_slots=2,
            rooms=[{"id": "R1", "capacity": 50, "features": [], "available_slots": [1, 2]}],
            instructors=[
                {"id": "P1", "available_slots": [1, 2]},
                {"id": "P2", "available_slots": [1, 2]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [2, "R1"]},
        )
        # Infeasible start has 2 neighbors, so a full sweep needs 1 + 2 = 3 evaluations.
        start = {"A": [1, "R1"], "B": [1, "R1"]}
        result = s.solve(
            instance,
            "hill_climbing",
            {"initial_assignment": start, "max_evaluations": 2},
        )
        self.assertEqual(result["status"], "STOPPED")
        self.assertEqual(result["reason"], "evaluation_budget")
        self.assertEqual(result["assignment"], start)
        self.assertEqual(result["metrics"], {"hard_violations": 1, "changed_exams": 1, "cost": 4})
        self.assertEqual(result["stats"]["objective_evaluations"], 1)
        self.assertEqual(result["stats"]["iterations"], 0)

    # --- 4) Successive repair ---
    def test_repair_sequence_accumulates_closures_and_shifts_reference(self):
        instance = _make_base_instance(
            num_slots=3,
            rooms=[
                {"id": "R1", "capacity": 50, "features": [], "available_slots": [1, 2, 3]},
                {"id": "R2", "capacity": 50, "features": [], "available_slots": [1, 2, 3]},
            ],
            instructors=[
                {"id": "P1", "available_slots": [1, 2, 3]},
                {"id": "P2", "available_slots": [1, 2, 3]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2, 3],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [1, "R2"]},
            closures=[{"room_id": "R1", "slots": [1]}],
        )
        original_instance = copy.deepcopy(instance)
        batches = [
            [{"room_id": "R2", "slots": [1]}],
            [],
        ]
        original_batches = copy.deepcopy(batches)

        result = s.repair_sequence(instance, batches, {"max_evaluations": 30})
        self.assertEqual(result["status"], "SOLVED")
        self.assertEqual(result["completed_stages"], 3)
        self.assertEqual(len(result["stages"]), 3)

        stage0, stage1, stage2 = result["stages"]
        self.assertEqual(stage0["before"], original_instance["original_schedule"])
        self.assertEqual(stage0["closures"], [{"room_id": "R1", "slots": [1]}])

        self.assertEqual(stage1["before"], stage0["assignment"])
        self.assertEqual(
            stage1["closures"],
            [{"room_id": "R1", "slots": [1]}, {"room_id": "R2", "slots": [1]}],
        )

        self.assertEqual(stage2["before"], stage1["assignment"])
        self.assertEqual(stage2["closures"], stage1["closures"])
        self.assertEqual(stage2["metrics"]["changed_exams"], 0)
        self.assertEqual(result["final_assignment"], stage2["assignment"])

        self.assertEqual(instance, original_instance)
        self.assertEqual(batches, original_batches)

    def test_repair_sequence_stops_on_failure_and_keeps_last_timetable(self):
        instance = _make_base_instance(
            num_slots=2,
            rooms=[{"id": "R1", "capacity": 50, "features": [], "available_slots": [1, 2]}],
            instructors=[
                {"id": "P1", "available_slots": [1, 2]},
                {"id": "P2", "available_slots": [1, 2]},
            ],
            exams=[
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1, 2],
                },
            ],
            original_schedule={"A": [1, "R1"], "B": [2, "R1"]},
            closures=[],
        )
        # Stage 1 closes slot 1 of R1, leaving only slot 2 for two exams -> UNSAT.
        # Stage 2 must never execute.
        result = s.repair_sequence(
            instance,
            [[{"room_id": "R1", "slots": [1]}], []],
            {"max_evaluations": 30},
        )
        self.assertEqual(result["status"], "UNSAT")
        self.assertEqual(result["completed_stages"], 1)
        self.assertEqual(len(result["stages"]), 2)

        stage0, stage1 = result["stages"]
        self.assertEqual(stage0["status"], "SOLVED")
        self.assertEqual(stage1["status"], "UNSAT")
        self.assertIsNone(stage1["hill_climbing"])
        self.assertIsNone(stage1["simulated_annealing"])
        self.assertIsNone(stage1["selected_method"])
        self.assertIsNone(stage1["assignment"])
        self.assertIsNone(stage1["metrics"])
        self.assertEqual(result["final_assignment"], stage0["assignment"])


if __name__ == "__main__":
    unittest.main()

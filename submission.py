"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations


def _is_valid_value(value):
    return (
            isinstance(value, list)
            and len(value) == 2
            and isinstance(value[0], int)
            and not isinstance(value[0], bool)
            and isinstance(value[1], str)
    )


def _find_exam(instance, exam_id):
    for exam in instance["exams"]:
        if exam["id"] == exam_id:
            return exam
    raise ValueError(f"Unknown exam id: {exam_id}")


def build_domains(instance):
    """Return each exam's domain in the required format and order."""
    num_slots = instance["num_slots"]

    closed_by_room = {}
    for entry in instance["closures"]:
        room_id = entry["room_id"]
        closed_by_room.setdefault(room_id, set()).update(entry["slots"])

    instructor_slots = {
        ins["id"]: set(ins["available_slots"])
        for ins in instance["instructors"]
    }

    room_info = []
    for room in instance["rooms"]:
        room_id = room["id"]
        open_slots = set(room["available_slots"]) - closed_by_room.get(room_id, set())
        room_info.append((room_id, room["capacity"], set(room["features"]), open_slots))

    domains = {}
    for exam in instance["exams"]:
        duration = exam["duration"]
        required_features = set(exam["required_features"])
        valid_exam_slots = set(exam["allowed_slots"]) & instructor_slots[exam["instructor"]]

        eligible_rooms = [
            (room_id, open_slots)
            for room_id, capacity, features, open_slots in room_info
            if capacity >= exam["students"] and required_features.issubset(features)
        ]

        domain = []
        for start in range(1, num_slots - duration + 2):
            occupied = range(start, start + duration)
            if not all(slot in valid_exam_slots for slot in occupied):
                continue
            for room_id, open_slots in eligible_rooms:
                if all(slot in open_slots for slot in occupied):
                    domain.append([start, room_id])

        domains[exam["id"]] = domain

    return domains


def pair_conflicts(instance, a, va, b, vb):
    """Return every violated pair rule in the order defined by the contract."""
    exam_a = _find_exam(instance, a)
    exam_b = _find_exam(instance, b)

    ta, ra = va
    tb, rb = vb
    da = exam_a["duration"]
    db = exam_b["duration"]

    conflicts = []
    overlaps = max(ta, tb) < min(ta + da, tb + db)

    if overlaps:
        if ra == rb:
            conflicts.append("room")
        if exam_a["instructor"] == exam_b["instructor"]:
            conflicts.append("instructor")
        if exam_a["groups"] and exam_b["groups"]:
            if not set(exam_a["groups"]).isdisjoint(exam_b["groups"]):
                conflicts.append("students")

    for rule in instance["min_gaps"]:
        ra_id, rb_id = rule["a"], rule["b"]
        if (ra_id == a and rb_id == b) or (ra_id == b and rb_id == a):
            gap = rule["free_slots"]
            if not (ta + da + gap <= tb or tb + db + gap <= ta):
                conflicts.append("gap")

    for rule in instance["precedence"]:
        before_id, after_id = rule["before"], rule["after"]
        gap = rule["free_slots"]
        if before_id == a and after_id == b:
            if not (ta + da + gap <= tb):
                conflicts.append(f"precedence:{before_id}>{after_id}")
        elif before_id == b and after_id == a:
            if not (tb + db + gap <= ta):
                conflicts.append(f"precedence:{before_id}>{after_id}")

    return conflicts


def evaluate(instance, assignment):
    """Return hard_violations, changed_exams, and cost for a complete assignment."""
    if not isinstance(assignment, dict):
        raise ValueError("Assignment must be a dict.")

    exam_ids = [exam["id"] for exam in instance["exams"]]
    if set(assignment.keys()) != set(exam_ids):
        raise ValueError("Assignment must contain every exam exactly once.")

    domains = build_domains(instance)
    for exam_id in exam_ids:
        val = assignment[exam_id]
        if not _is_valid_value(val):
            raise ValueError(f"Invalid value format for exam {exam_id}: {val!r}")
        if val not in domains[exam_id]:
            raise ValueError(f"Value {val!r} is not in domain of exam {exam_id}.")

    hard_violations = 0
    num_exams = len(exam_ids)
    for i in range(num_exams):
        ei = exam_ids[i]
        vi = assignment[ei]
        for j in range(i + 1, num_exams):
            ej = exam_ids[j]
            hard_violations += len(pair_conflicts(instance, ei, vi, ej, assignment[ej]))

    original = instance["original_schedule"]
    changed_exams = sum(
        1 for exam_id in exam_ids if assignment[exam_id] != original[exam_id]
    )

    cost = (num_exams + 1) * hard_violations + changed_exams
    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": cost,
    }


def evaluate_move(instance, state, exam, new_value, current_metrics):
    """Update all metrics by checking only the pairs that include exam.

    current_metrics must describe state before the move. See support/API.md.
    """
    # TODO: Implement this function.
    raise NotImplementedError('تابع evaluate_move را در submission.py تکمیل کنید.')


def select_mrv(instance, assignment, domains):
    """Return the next exam ID, or None when all exams are assigned."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع select_mrv را در submission.py تکمیل کنید.')


def forward_check(instance, assignment, domains, assigned_exam):
    """Return pruned domains, or None if a domain is empty."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع forward_check را در submission.py تکمیل کنید.')


def hill_step(instance, state):
    """Return the best strictly improving neighbor, or None if there is none."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع hill_step را در submission.py تکمیل کنید.')


def choose_neighbor(instance, state, rng):
    """Sample a neighbor uniformly, or return None when there are no neighbors."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع choose_neighbor را در submission.py تکمیل کنید.')


def accept_move(delta, temperature, u):
    """Return a bool. Use a positive, finite temperature and u in [0, 1)."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع accept_move را در submission.py تکمیل کنید.')


def solve(instance, method, config=None):
    """Run one of the methods defined in support/API.md.

    Required: bt, bt_mrv, bt_fc, bt_mrv_fc, hill_climbing, simulated_annealing.
    Bonus: bt_mrv_fc_ac3. See the API for budgets, result fields, and trace events.
    """
    # TODO: Implement this function.
    raise NotImplementedError('تابع solve را در submission.py تکمیل کنید.')


def ac3(instance, domains):
    """Bonus: Return arc-consistent domains or None if a domain becomes empty."""
    # TODO (optional): Implement AC-3.
    raise NotImplementedError('تابع ac3 را در submission.py تکمیل کنید.')


def repair_sequence(instance, closure_batches, config=None):
    """Repair the initial closure and then each additional batch in order.

    Call solve for each stage. Use the last successful timetable as the
    reference for counting changes in the next stage.
    """
    # TODO: Implement this function.
    raise NotImplementedError('تابع repair_sequence را در submission.py تکمیل کنید.')

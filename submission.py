"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations

from collections import deque
import copy
import math
import random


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


def _copy_assignment(assignment):
    return {exam_id: list(value) for exam_id, value in assignment.items()}


def _copy_domains(domains):
    return {
        exam_id: [list(value) for value in values]
        for exam_id, values in domains.items()
    }


def _empty_stats():
    return {
        "nodes": 0,
        "backtracks": 0,
        "constraint_checks": 0,
        "pruned_values": 0,
        "objective_evaluations": 0,
        "accepted_moves": 0,
        "accepted_worse": 0,
        "iterations": 0,
        "ac3_pruned_values": 0,
    }


def _validate_positive_int(value, name):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def _validate_finite_positive(value, name):
    if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
    ):
        raise ValueError(f"{name} must be a positive finite number.")
    return float(value)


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


def _evaluate_move_unchecked(instance, exam_ids, state, exam, new_value, current_metrics):
    old_value = state[exam]
    if old_value == new_value:
        return {
            "hard_violations": current_metrics["hard_violations"],
            "changed_exams": current_metrics["changed_exams"],
            "cost": current_metrics["cost"],
        }

    old_h = 0
    new_h = 0
    for other in exam_ids:
        if other == exam:
            continue
        other_val = state[other]
        old_h += len(pair_conflicts(instance, exam, old_value, other, other_val))
        new_h += len(pair_conflicts(instance, exam, new_value, other, other_val))

    hard_violations = current_metrics["hard_violations"] - old_h + new_h
    orig_val = instance["original_schedule"][exam]
    old_changed = 1 if old_value != orig_val else 0
    new_changed = 1 if new_value != orig_val else 0
    changed_exams = current_metrics["changed_exams"] - old_changed + new_changed
    cost = (len(exam_ids) + 1) * hard_violations + changed_exams

    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": cost,
    }


def evaluate_move(instance, state, exam, new_value, current_metrics):
    """Update all metrics by checking only the pairs that include exam.

    current_metrics must describe state before the move. See support/API.md.
    """
    if not isinstance(state, dict):
        raise ValueError("State must be a dict.")

    exam_ids = [item["id"] for item in instance["exams"]]
    if set(state.keys()) != set(exam_ids) or exam not in state:
        raise ValueError(f"Invalid state or unknown exam id: {exam!r}")

    domains = build_domains(instance)
    if not _is_valid_value(new_value) or new_value not in domains[exam]:
        raise ValueError(f"Invalid value {new_value!r} for exam {exam}.")
    if not _is_valid_value(state[exam]) or state[exam] not in domains[exam]:
        raise ValueError(f"Current value {state[exam]!r} for exam {exam} is not in its domain.")

    return _evaluate_move_unchecked(instance, exam_ids, state, exam, new_value, current_metrics)


def _select_mrv_with_stats(instance, assignment, domains, stats=None):
    best_exam = None
    best_count = None

    for exam in instance["exams"]:
        exam_id = exam["id"]
        if exam_id in assignment:
            continue

        legal_count = 0
        for value in domains[exam_id]:
            consistent = True
            for other, other_val in assignment.items():
                if stats is not None:
                    stats["constraint_checks"] += 1
                if pair_conflicts(instance, exam_id, value, other, other_val):
                    consistent = False
                    break
            if consistent:
                legal_count += 1

        if best_count is None or legal_count < best_count:
            best_exam = exam_id
            best_count = legal_count

    return best_exam


def select_mrv(instance, assignment, domains):
    """Return the next exam ID, or None when all exams are assigned."""
    return _select_mrv_with_stats(instance, assignment, domains, stats=None)


def _forward_check_with_stats(instance, assignment, domains, assigned_exam, stats=None):
    assigned_val = assignment[assigned_exam]
    new_domains = {}

    for exam in instance["exams"]:
        exam_id = exam["id"]
        if exam_id == assigned_exam:
            new_domains[exam_id] = [list(assigned_val)]
            continue
        if exam_id in assignment:
            new_domains[exam_id] = [list(v) for v in domains[exam_id]]
            continue

        kept = []
        removed = 0
        for value in domains[exam_id]:
            if stats is not None:
                stats["constraint_checks"] += 1
            if pair_conflicts(instance, assigned_exam, assigned_val, exam_id, value):
                removed += 1
            else:
                kept.append(list(value))

        if stats is not None:
            stats["pruned_values"] += removed

        if not kept:
            return None
        new_domains[exam_id] = kept

    return new_domains


def forward_check(instance, assignment, domains, assigned_exam):
    """Return pruned domains, or None if a domain is empty."""
    return _forward_check_with_stats(instance, assignment, domains, assigned_exam, stats=None)


def _revise(instance, domains, xi, xj):
    revised = False
    kept = []
    dj = domains[xj]
    for vi in domains[xi]:
        if any(not pair_conflicts(instance, xi, vi, xj, vj) for vj in dj):
            kept.append(vi)
        else:
            revised = True
    if revised:
        domains[xi] = kept
    return revised


def ac3(instance, domains):
    """Bonus: Return arc-consistent domains or None if a domain becomes empty."""
    exam_ids = [exam["id"] for exam in instance["exams"]]
    pruned = _copy_domains(domains)

    if any(not pruned.get(eid) for eid in exam_ids):
        return None

    queue = deque(
        (xi, xj)
        for xi in exam_ids
        for xj in exam_ids
        if xi != xj
    )
    in_queue = set(queue)

    while queue:
        xi, xj = queue.popleft()
        in_queue.discard((xi, xj))

        if _revise(instance, pruned, xi, xj):
            if not pruned[xi]:
                return None
            for xk in exam_ids:
                if xk != xi and xk != xj:
                    arc = (xk, xi)
                    if arc not in in_queue:
                        queue.append(arc)
                        in_queue.add(arc)

    return pruned


def _neighbor_count(exam_ids, domains, state):
    total = 0
    for exam_id in exam_ids:
        cur = state[exam_id]
        total += sum(1 for value in domains[exam_id] if value != cur)
    return total


def _best_neighbor(instance, domains, state, current_metrics):
    exam_ids = [exam["id"] for exam in instance["exams"]]
    best_state = None
    best_metrics = None
    eval_count = 0

    for exam_id in exam_ids:
        old_value = state[exam_id]
        for candidate_value in domains[exam_id]:
            if candidate_value == old_value:
                continue
            metrics = _evaluate_move_unchecked(
                instance, exam_ids, state, exam_id, candidate_value, current_metrics
            )
            eval_count += 1
            if best_metrics is None or metrics["cost"] < best_metrics["cost"]:
                best_metrics = metrics
                best_state = _copy_assignment(state)
                best_state[exam_id] = list(candidate_value)

    return best_state, best_metrics, eval_count


def hill_step(instance, state):
    """Return the best strictly improving neighbor, or None if there is none."""
    domains = build_domains(instance)
    current_metrics = evaluate(instance, state)
    best_state, best_metrics, _ = _best_neighbor(instance, domains, state, current_metrics)
    if best_metrics is not None and best_metrics["cost"] < current_metrics["cost"]:
        return best_state
    return None


def _pick_neighbor(instance, domains, state, rng):
    exam_ids = [exam["id"] for exam in instance["exams"]]
    total = _neighbor_count(exam_ids, domains, state)
    if total == 0:
        return None

    index = rng.randrange(total)
    cursor = 0
    for exam_id in exam_ids:
        cur = state[exam_id]
        for value in domains[exam_id]:
            if value == cur:
                continue
            if cursor == index:
                neighbor = _copy_assignment(state)
                neighbor[exam_id] = list(value)
                return neighbor, exam_id, list(value)
            cursor += 1
    return None


def choose_neighbor(instance, state, rng):
    """Sample a neighbor uniformly, or return None when there are no neighbors."""
    domains = build_domains(instance)
    picked = _pick_neighbor(instance, domains, state, rng)
    return None if picked is None else picked[0]


def accept_move(delta, temperature, u):
    """Return a bool. Use a positive, finite temperature and u in [0, 1)."""
    temp = _validate_finite_positive(temperature, "temperature")
    if (
            isinstance(u, bool)
            or not isinstance(u, (int, float))
            or not math.isfinite(u)
            or not (0.0 <= u < 1.0)
    ):
        raise ValueError("u must be a finite number in [0, 1).")
    if delta <= 0:
        return True
    return u < math.exp(-delta / temp)


def _solve_csp(instance, use_mrv, use_fc, max_nodes, trace_enabled, use_ac3=False):
    exam_ids = [exam["id"] for exam in instance["exams"]]
    stats = _empty_stats()
    trace = []
    domains = build_domains(instance)

    if any(not domains[eid] for eid in exam_ids):
        return {
            "status": "UNSAT",
            "assignment": None,
            "reason": "empty_domain",
            "metrics": None,
            "stats": stats,
            "trace": trace,
        }

    if use_ac3:
        before_ac3 = _copy_domains(domains)
        pruned_domains = ac3(instance, domains)
        if trace_enabled:
            trace.append({
                "event": "ac3",
                "before": before_ac3,
                "after": None if pruned_domains is None else _copy_domains(pruned_domains),
            })
        if pruned_domains is None:
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "ac3_inconsistent",
                "metrics": None,
                "stats": stats,
                "trace": trace,
            }
        before_count = sum(len(before_ac3[eid]) for eid in exam_ids)
        after_count = sum(len(pruned_domains[eid]) for eid in exam_ids)
        stats["ac3_pruned_values"] = before_count - after_count
        domains = pruned_domains

    budget_hit = False

    def backtrack(assignment, current_domains):
        nonlocal budget_hit
        if stats["nodes"] >= max_nodes:
            budget_hit = True
            return None
        stats["nodes"] += 1

        if len(assignment) == len(exam_ids):
            return _copy_assignment(assignment)

        if use_mrv:
            exam = _select_mrv_with_stats(instance, assignment, current_domains, stats)
        else:
            exam = next(eid for eid in exam_ids if eid not in assignment)

        if trace_enabled:
            trace.append({
                "event": "select",
                "assignment": _copy_assignment(assignment),
                "domains": _copy_domains(current_domains),
                "exam": exam,
            })

        for value in current_domains[exam]:
            consistent = True
            for other, other_val in assignment.items():
                stats["constraint_checks"] += 1
                if pair_conflicts(instance, exam, value, other, other_val):
                    consistent = False
                    break
            if not consistent:
                continue

            assignment[exam] = list(value)
            if trace_enabled:
                trace.append({
                    "event": "assign",
                    "exam": exam,
                    "value": list(value),
                })

            next_domains = current_domains
            if use_fc:
                next_domains = _forward_check_with_stats(
                    instance, assignment, current_domains, exam, stats
                )
                if trace_enabled:
                    trace.append({
                        "event": "forward_check",
                        "exam": exam,
                        "assignment": _copy_assignment(assignment),
                        "before": _copy_domains(current_domains),
                        "after": None if next_domains is None else _copy_domains(next_domains),
                    })

            if next_domains is not None:
                solution = backtrack(assignment, next_domains)
                if solution is not None:
                    return solution
                if budget_hit:
                    del assignment[exam]
                    return None

            del assignment[exam]
            if trace_enabled:
                trace.append({"event": "undo", "exam": exam})

        stats["backtracks"] += 1
        return None

    solution = backtrack({}, domains)
    if solution is not None:
        return {
            "status": "SOLVED",
            "assignment": solution,
            "reason": "feasible",
            "metrics": evaluate(instance, solution),
            "stats": stats,
            "trace": trace,
        }
    if budget_hit:
        return {
            "status": "STOPPED",
            "assignment": None,
            "reason": "node_budget",
            "metrics": None,
            "stats": stats,
            "trace": trace,
        }
    return {
        "status": "UNSAT",
        "assignment": None,
        "reason": "exhausted",
        "metrics": None,
        "stats": stats,
        "trace": trace,
    }


def _solve_hill_climbing(
        instance, domains, current, current_metrics, max_evaluations, trace_enabled
):
    exam_ids = [exam["id"] for exam in instance["exams"]]
    stats = _empty_stats()
    stats["objective_evaluations"] = 1
    best_state = _copy_assignment(current)
    best_metrics = dict(current_metrics)
    trace = []

    if trace_enabled:
        trace.append({
            "event": "initial",
            "state": _copy_assignment(current),
            "metrics": dict(current_metrics),
            "evaluations": 1,
        })

    if best_metrics["cost"] == 0:
        reason = "zero_cost"
    else:
        reason = "evaluation_budget"
        while True:
            total_neighbors = _neighbor_count(exam_ids, domains, current)
            if total_neighbors == 0:
                reason = "no_neighbors"
                break
            if stats["objective_evaluations"] + total_neighbors > max_evaluations:
                reason = "evaluation_budget"
                break

            candidate, candidate_metrics, evaluated = _best_neighbor(
                instance, domains, current, current_metrics
            )
            stats["objective_evaluations"] += evaluated
            stats["iterations"] += 1

            accepted = candidate_metrics["cost"] < current_metrics["cost"]
            if trace_enabled:
                trace.append({
                    "event": "hill_step",
                    "before": _copy_assignment(current),
                    "candidate": _copy_assignment(candidate),
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"],
                })

            if not accepted:
                reason = "local_optimum"
                break

            current = candidate
            current_metrics = candidate_metrics
            stats["accepted_moves"] += 1
            best_state = _copy_assignment(current)
            best_metrics = dict(current_metrics)

            if best_metrics["cost"] == 0:
                reason = "zero_cost"
                break

    status = "SOLVED" if best_metrics["hard_violations"] == 0 else "STOPPED"
    return {
        "status": status,
        "assignment": best_state,
        "reason": reason,
        "metrics": best_metrics,
        "stats": stats,
        "trace": trace,
    }


def _solve_simulated_annealing(
        instance,
        domains,
        current,
        current_metrics,
        max_evaluations,
        rng,
        initial_temp,
        alpha,
        min_temp,
        trace_enabled,
):
    exam_ids = [exam["id"] for exam in instance["exams"]]
    stats = _empty_stats()
    stats["objective_evaluations"] = 1
    best_state = _copy_assignment(current)
    best_metrics = dict(current_metrics)
    trace = []

    if trace_enabled:
        trace.append({
            "event": "initial",
            "state": _copy_assignment(current),
            "metrics": dict(current_metrics),
            "evaluations": 1,
        })

    if best_metrics["cost"] == 0:
        reason = "zero_cost"
    elif _neighbor_count(exam_ids, domains, current) == 0:
        reason = "no_neighbors"
    else:
        step = 0
        reason = "evaluation_budget"
        while True:
            if stats["objective_evaluations"] >= max_evaluations:
                reason = "evaluation_budget"
                break

            temp = initial_temp * (alpha ** step)
            if temp < min_temp:
                reason = "temperature"
                break

            picked = _pick_neighbor(instance, domains, current, rng)
            if picked is None:
                reason = "no_neighbors"
                break
            candidate, exam_id, new_value = picked
            u = rng.random()

            candidate_metrics = _evaluate_move_unchecked(
                instance, exam_ids, current, exam_id, new_value, current_metrics
            )
            stats["objective_evaluations"] += 1
            stats["iterations"] += 1

            delta = candidate_metrics["cost"] - current_metrics["cost"]
            accepted = accept_move(delta, temp, u)

            if trace_enabled:
                trace.append({
                    "event": "proposal",
                    "step": step,
                    "before": _copy_assignment(current),
                    "candidate": _copy_assignment(candidate),
                    "delta": delta,
                    "temperature": temp,
                    "u": u,
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"],
                })

            if accepted:
                current = candidate
                current_metrics = candidate_metrics
                stats["accepted_moves"] += 1
                if delta > 0:
                    stats["accepted_worse"] += 1
                if current_metrics["cost"] < best_metrics["cost"]:
                    best_state = _copy_assignment(current)
                    best_metrics = dict(current_metrics)
                    if best_metrics["cost"] == 0:
                        reason = "zero_cost"
                        break

            step += 1

    status = "SOLVED" if best_metrics["hard_violations"] == 0 else "STOPPED"
    return {
        "status": status,
        "assignment": best_state,
        "reason": reason,
        "metrics": best_metrics,
        "stats": stats,
        "trace": trace,
    }


def solve(instance, method, config=None):
    """Run one of the methods defined in support/API.md.

    Required: bt, bt_mrv, bt_fc, bt_mrv_fc, hill_climbing, simulated_annealing.
    Bonus: bt_mrv_fc_ac3. See the API for budgets, result fields, and trace events.
    """
    cfg = dict(config or {})
    trace_enabled = bool(cfg.get("trace", False))

    csp_modes = {
        "bt": (False, False, False),
        "bt_mrv": (True, False, False),
        "bt_fc": (False, True, False),
        "bt_mrv_fc": (True, True, False),
        "bt_mrv_fc_ac3": (True, True, True),
    }
    if method in csp_modes:
        max_nodes = _validate_positive_int(cfg.get("max_nodes", 100000), "max_nodes")
        use_mrv, use_fc, use_ac3 = csp_modes[method]
        return _solve_csp(
            instance, use_mrv, use_fc, max_nodes, trace_enabled, use_ac3=use_ac3
        )

    if method in ("hill_climbing", "simulated_annealing"):
        max_evaluations = _validate_positive_int(
            cfg.get("max_evaluations", 10000), "max_evaluations"
        )
        exam_ids = [exam["id"] for exam in instance["exams"]]
        if method == "simulated_annealing":
            initial_temp = _validate_finite_positive(
                cfg.get("temperature", len(exam_ids) + 1), "temperature"
            )
            alpha = cfg.get("alpha", 0.995)
            if (
                    isinstance(alpha, bool)
                    or not isinstance(alpha, (int, float))
                    or not math.isfinite(alpha)
                    or not (0.0 < alpha < 1.0)
            ):
                raise ValueError("alpha must be strictly between 0 and 1.")
            alpha = float(alpha)
            min_temp = _validate_finite_positive(
                cfg.get("min_temperature", 0.000001), "min_temperature"
            )
            if min_temp >= initial_temp:
                raise ValueError("min_temperature must be lower than temperature.")

        domains = build_domains(instance)
        if any(not domains[eid] for eid in exam_ids):
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "empty_domain",
                "metrics": None,
                "stats": _empty_stats(),
                "trace": [],
            }

        rng = random.Random(cfg.get("seed", 0))
        initial = cfg.get("initial_assignment")
        if initial is None:
            current = {eid: list(rng.choice(domains[eid])) for eid in exam_ids}
            current_metrics = evaluate(instance, current)
        else:
            current_metrics = evaluate(instance, initial)
            current = _copy_assignment(initial)

        if method == "hill_climbing":
            return _solve_hill_climbing(
                instance, domains, current, current_metrics, max_evaluations, trace_enabled
            )
        return _solve_simulated_annealing(
            instance,
            domains,
            current,
            current_metrics,
            max_evaluations,
            rng,
            initial_temp,
            alpha,
            min_temp,
            trace_enabled,
        )

    raise ValueError(f"Unknown method: {method}")


def repair_sequence(instance, closure_batches, config=None):
    """Repair the initial closure and then each additional batch in order.

    Call solve for each stage. Use the last successful timetable as the
    reference for counting changes in the next stage.
    """
    base_cfg = dict(config or {})
    base_cfg.pop("initial_assignment", None)
    base_seed = base_cfg.get("seed", 0)
    if not isinstance(base_seed, int) or isinstance(base_seed, bool):
        raise ValueError("seed must be an integer.")

    accumulated_closures = copy.deepcopy(instance["closures"])
    reference = _copy_assignment(instance["original_schedule"])
    last_successful = _copy_assignment(instance["original_schedule"])
    batches = [[]] + [list(batch) for batch in closure_batches]

    stages = []
    completed_stages = 0

    for index, batch in enumerate(batches):
        accumulated_closures.extend(copy.deepcopy(batch))
        stage_closures = copy.deepcopy(accumulated_closures)
        stage_before = _copy_assignment(reference)

        stage_instance = copy.deepcopy(instance)
        stage_instance["original_schedule"] = _copy_assignment(stage_before)
        stage_instance["closures"] = copy.deepcopy(stage_closures)

        stage_cfg = copy.deepcopy(base_cfg)
        stage_cfg["seed"] = base_seed + index

        baseline = solve(stage_instance, "bt_mrv_fc", copy.deepcopy(stage_cfg))
        if baseline["status"] != "SOLVED":
            stages.append({
                "index": index,
                "before": stage_before,
                "closures": stage_closures,
                "baseline": baseline,
                "hill_climbing": None,
                "simulated_annealing": None,
                "selected_method": None,
                "assignment": None,
                "metrics": None,
                "status": baseline["status"],
            })
            return {
                "status": baseline["status"],
                "completed_stages": completed_stages,
                "final_assignment": _copy_assignment(last_successful),
                "stages": stages,
            }

        hc_cfg = copy.deepcopy(stage_cfg)
        hc_cfg["initial_assignment"] = _copy_assignment(baseline["assignment"])
        hc_result = solve(stage_instance, "hill_climbing", hc_cfg)

        sa_cfg = copy.deepcopy(stage_cfg)
        sa_cfg["initial_assignment"] = _copy_assignment(baseline["assignment"])
        sa_result = solve(stage_instance, "simulated_annealing", sa_cfg)

        selected_method = "bt_mrv_fc"
        selected_result = baseline
        for name, candidate in (
                ("hill_climbing", hc_result),
                ("simulated_annealing", sa_result),
        ):
            if (
                    candidate["status"] == "SOLVED"
                    and candidate["metrics"]["cost"] < selected_result["metrics"]["cost"]
            ):
                selected_method = name
                selected_result = candidate

        chosen_assignment = _copy_assignment(selected_result["assignment"])
        chosen_metrics = dict(selected_result["metrics"])

        stages.append({
            "index": index,
            "before": stage_before,
            "closures": stage_closures,
            "baseline": baseline,
            "hill_climbing": hc_result,
            "simulated_annealing": sa_result,
            "selected_method": selected_method,
            "assignment": chosen_assignment,
            "metrics": chosen_metrics,
            "status": "SOLVED",
        })

        reference = _copy_assignment(chosen_assignment)
        last_successful = _copy_assignment(chosen_assignment)
        completed_stages += 1

    return {
        "status": "SOLVED",
        "completed_stages": completed_stages,
        "final_assignment": _copy_assignment(last_successful),
        "stages": stages,
    }


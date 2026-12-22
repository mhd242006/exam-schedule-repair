"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations


def build_domains(instance):
    """Return each exam's domain in the required format and order."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع build_domains را در submission.py تکمیل کنید.')


def pair_conflicts(instance, a, va, b, vb):
    """Return every violated pair rule in the order defined by the contract."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع pair_conflicts را در submission.py تکمیل کنید.')


def evaluate(instance, assignment):
    """Return hard_violations, changed_exams, and cost for a complete assignment."""
    # TODO: Implement this function.
    raise NotImplementedError('تابع evaluate را در submission.py تکمیل کنید.')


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

"""Public tests: run python -m unittest support.public_tests -v from the project folder.

Before implementation, NotImplementedError is expected. These tests do not
contain the full assessment or a solver implementation.
"""
import copy
import json
import math
from pathlib import Path
import random
import unittest
import submission as s

ROOT=Path(__file__).resolve().parent
def load(name):return json.loads((ROOT/'instances'/name).read_text(encoding='utf-8'))


class PublicTests(unittest.TestCase):
    def test_duration_and_closure(self):
        I=load('01_tutorial.json');old=copy.deepcopy(I)
        D=s.build_domains(I)
        self.assertEqual(D['A'],[[3,'R1'],[4,'R1'],[5,'R1']])
        self.assertEqual(I,old)

    def test_atomic_conflicts(self):
        I=load('01_tutorial.json')
        self.assertEqual(s.pair_conflicts(I,'A',[3,'R1'],'B',[3,'R1']),
                         ['room','instructor','students'])

    def test_objective_and_one_change_per_exam(self):
        I=load('07_swap_trap.json');state=dict(A=[1,'R2'],B=[1,'R1'])
        self.assertEqual(s.evaluate(I,state),dict(hard_violations=0,changed_exams=2,cost=2))

    def test_mrv_current_legal_values(self):
        I=load('08_backtrack_restore.json');D=s.build_domains(I)
        self.assertEqual(s.select_mrv(I,{},D),'B')
        D['A']=[]
        self.assertEqual(s.select_mrv(I,{},D),'A')

    def test_evaluate_rejects_invalid_assignment(self):
        I=load('07_swap_trap.json')
        with self.assertRaises(ValueError):s.evaluate(I,{'A':[1,'R1']})
        with self.assertRaises(ValueError):s.evaluate(I,dict(A=[1.0,'R1'],B=[1,'R2']))

    def test_forward_check_restoration(self):
        I=load('08_backtrack_restore.json');D=s.build_domains(I);old=copy.deepcopy(D)
        self.assertIsNone(s.forward_check(I,{'A':[1,'R1']},D,'A'))
        self.assertEqual(D,old)
        keep=s.forward_check(I,{'A':[2,'R1']},D,'A')
        self.assertEqual(keep['B'],[[1,'R1']])

    def test_move_matches_full_cost(self):
        instance = load('07_swap_trap.json')
        start = copy.deepcopy(instance['original_schedule'])
        before = copy.deepcopy(start)
        target = dict(start, A=list(start['B']))
        actual = s.evaluate_move(instance, start, 'A', target['A'], s.evaluate(instance, start))
        self.assertEqual(actual, s.evaluate(instance, target))
        self.assertEqual(start, before)

    def test_sequence_reuses_last_timetable(self):
        instance = load('01_tutorial.json')
        result = s.repair_sequence(instance, [[]], {'max_evaluations': 40})
        self.assertEqual(result['completed_stages'], 2)
        first, second = result['stages']
        self.assertEqual(second['before'], first['assignment'])
        self.assertEqual(second['closures'], first['closures'])
        self.assertEqual(result['final_assignment'], second['assignment'])

    def test_hill_trap(self):
        I=load('07_swap_trap.json');start=dict(A=[1,'R2'],B=[1,'R1'])
        self.assertIsNone(s.hill_step(I,start))

    def test_sa_acceptance(self):
        self.assertTrue(s.accept_move(-1,2,.99))
        self.assertTrue(s.accept_move(0,2,.99))
        self.assertTrue(s.accept_move(1,2,.5))
        self.assertFalse(s.accept_move(1,2,.9))
        with self.assertRaises(ValueError):s.accept_move(1,0,.5)

    def test_neighbor_changes_one_exam(self):
        I=load('07_swap_trap.json');start=dict(A=[1,'R2'],B=[1,'R1'])
        out=s.choose_neighbor(I,start,random.Random(2))
        self.assertEqual(sum(out[v]!=start[v] for v in start),1)

    def test_all_required_csp_modes(self):
        I=load('08_backtrack_restore.json')
        for method in ['bt','bt_mrv','bt_fc','bt_mrv_fc']:
            with self.subTest(method=method):
                R=s.solve(I,method,{'max_nodes':100000})
                self.assertEqual(R['status'],'SOLVED')
                self.assertEqual(R['assignment'],I['original_schedule'])

    def test_nonempty_unsat(self):
        I=load('05_unsat_nonempty.json')
        R=s.solve(I,'bt_mrv_fc',{'max_nodes':100000})
        self.assertEqual(R['status'],'UNSAT')

    def test_budget_is_not_unsat(self):
        I=load('08_backtrack_restore.json')
        R=s.solve(I,'bt',{'max_nodes':1})
        self.assertEqual(R['status'],'STOPPED')

    def test_local_no_neighbors(self):
        I=load('09_no_neighbors.json')
        for method in ['hill_climbing','simulated_annealing']:
            with self.subTest(method=method):
                R=s.solve(I,method,{'initial_assignment':I['original_schedule'],'max_evaluations':10})
                self.assertEqual(R['status'],'SOLVED')
                self.assertEqual(R['metrics']['cost'],0)


if __name__=='__main__':unittest.main()

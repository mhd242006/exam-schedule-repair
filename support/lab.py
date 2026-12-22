"""Offline trace viewer; contains no search algorithm.

Without arguments: print the path to the supplied demo. With --instance and --result:
view a student's own recorded run. Only the Python standard library is needed.
"""
from __future__ import annotations
import argparse
import copy
import importlib.util
import json
import shutil
import sys
from pathlib import Path
import webbrowser

ROOT = Path(__file__).resolve().parent


def has_recording(result):
    trace = result.get('trace')
    if not isinstance(trace, list):
        return False
    meta = result.get('_repairlab', {})
    if isinstance(meta, dict) and 'trace_requested' in meta:
        return meta['trace_requested'] is True
    # Older results did not record the trace flag. An empty domain may end
    # search before any event is emitted.
    return bool(trace) or result.get('reason') == 'empty_domain'


def load_module(path):
    spec = importlib.util.spec_from_file_location('viewer_submission', path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).resolve().parent))
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_entry(instance, result, method, model, label=None):
    """Convert recorded snapshots into frames, using the submitted model only."""
    domains = model.build_domains(instance)
    active = copy.deepcopy(domains)
    state = {}
    stack = []
    best = None
    frames = []
    ids = [e['id'] for e in instance['exams']]

    def metrics(s):
        return model.evaluate(instance, s) if set(s) == set(ids) else None

    def frame(event, candidate=None, before_domains=None):
        nonlocal best
        score = metrics(state)
        if score and (best is None or score['cost'] < best['metrics']['cost']):
            best = {'state': copy.deepcopy(state), 'metrics': score}
        conflicts = []
        for i, a in enumerate(ids):
            if a not in state:
                continue
            for b in ids[i+1:]:
                if b in state:
                    for rule in model.pair_conflicts(instance, a, state[a], b, state[b]):
                        conflicts.append({'a': a, 'b': b, 'rule': rule})
        legal = {v: sum(all(not model.pair_conflicts(instance, v, x, u, y)
                           for u, y in state.items() if u != v) for x in active[v])
                 for v in ids if v not in state}
        removed = []
        if before_domains is not None and event.get('after') is not None:
            for v in ids:
                if v not in state:
                    removed.extend({'exam': v, 'value': x} for x in before_domains[v]
                                   if x not in active[v])
        frames.append(copy.deepcopy(dict(event=event, state=state, domains=active,
            metrics=score, best=best, legal_counts=legal, conflicts=conflicts,
            removed=removed, candidate=candidate,
            candidate_metrics=metrics(candidate) if candidate is not None else None)))

    for event in result.get('trace', []):
        kind = event['event']
        old = None
        candidate = None
        if kind == 'ac3':
            old = event['before']
            if event['after'] is not None:
                active = copy.deepcopy(event['after'])
        elif kind == 'select':
            state = copy.deepcopy(event['assignment'])
            active = copy.deepcopy(event['domains'])
        elif kind == 'assign':
            stack.append(copy.deepcopy(active))
            state[event['exam']] = list(event['value'])
        elif kind == 'forward_check':
            state = copy.deepcopy(event['assignment'])
            old = event['before']
            if event['after'] is not None:
                active = copy.deepcopy(event['after'])
        elif kind == 'undo':
            state.pop(event['exam'], None)
            if stack:
                active = stack.pop()
        elif kind == 'initial':
            state = copy.deepcopy(event['state'])
        elif kind in ('hill_step', 'proposal'):
            candidate = copy.deepcopy(event['candidate'])
            state = copy.deepcopy(candidate if event['accepted'] else event['before'])
        frame(event, candidate, old)
    # The returned best state may differ from the last state visited by SA.
    if result.get('assignment') is not None:
        state = copy.deepcopy(result['assignment'])
    frame({'event': 'finish', 'status': result['status'], 'reason': result['reason']})
    return dict(label=label or method, method=method, instance=instance,
                result=result, frames=frames)


def render(entries, output, source='اجرای دانشجو'):
    template = (ROOT/'viewer_fa_template.html').read_text(encoding='utf-8')
    payload = json.dumps({'term': 'پاییز ۱۴۰۵', 'source': source, 'entries': entries},
                         ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')
    page = template.replace('__LAB_DATA__', payload)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding='utf-8')
    return output


def main():
    p = argparse.ArgumentParser(description='ساخت بازپخش اجرای ثبت‌شده یا باز کردن دمو.')
    p.add_argument('--instance', type=Path)
    p.add_argument('--result', type=Path)
    p.add_argument('--method', help='نام روش، برای نتیجه‌های قدیمی که این اطلاعات را ندارند')
    p.add_argument('--module', type=Path, default=ROOT.parent/'submission.py')
    p.add_argument('--output', type=Path, default=None)
    p.add_argument('--open', action='store_true')
    a = p.parse_args()
    if bool(a.instance) != bool(a.result):
        p.error('گزینه‌های --instance و --result را با هم وارد کنید.')
    demo = ROOT.parent/'Demo.html'
    if a.result:
        instance = json.loads(a.instance.read_text(encoding='utf-8'))
        result = json.loads(a.result.read_text(encoding='utf-8'))
        if not has_recording(result):
            p.error('رویدادهای این اجرا ثبت نشده‌اند. نمونه را با گزینه‌ی --trace دوباره اجرا کنید.')
        method = a.method or result.get('_repairlab', {}).get('method')
        if not method:
            p.error('نام روش را با --method وارد کنید.')
        entry = build_entry(instance, result, method, load_module(a.module))
        output = render([entry], a.output or a.result.with_suffix('.html'))
    else:
        output = a.output or demo
        if output.resolve() != demo.resolve():
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(demo, output)
    print('در مرورگر باز کنید:', output.resolve())
    if a.open:
        webbrowser.open(output.resolve().as_uri())


if __name__ == '__main__':
    main()

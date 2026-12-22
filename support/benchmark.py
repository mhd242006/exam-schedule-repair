"""Controlled 2x2 CSP experiment and paired, multi-start local experiments."""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
from experiment_tools import write_csv, make_summary

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description='مقایسه‌ی حالت‌های جست‌وجو با ورودی و تنظیمات مشترک.')
    p.add_argument('--output', type=Path, default=Path('results/benchmark'))
    p.add_argument('--bonus', action='store_true')
    p.add_argument('--module', type=Path, default=ROOT.parent/'submission.py')
    p.add_argument('--quick', action='store_true', help='اجرای آزمایش کوتاه برای تمرین')
    a = p.parse_args()
    spec = importlib.util.spec_from_file_location('experiment_submission', a.module)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(a.module.resolve().parent))
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    settings = json.loads((ROOT/'benchmark_config.json').read_text(encoding='utf-8'))
    frozen = json.loads((ROOT/'starts/local_starts.json').read_text(encoding='utf-8'))
    certificates = json.loads((ROOT/'certificates.json').read_text(encoding='utf-8'))
    if a.quick:
        settings['seeds'] = settings['seeds'][:2]
        settings['max_evaluations'] = min(settings['max_evaluations'],400)
        settings['main_instances'] = ['01_tutorial.json','05_unsat_nonempty.json','06_empty_domain.json']
    a.output.mkdir(parents=True,exist_ok=True)
    rows, used, input_hashes = [], {}, {}

    def read_instance(name):
        raw = (ROOT/'instances'/name).read_bytes()
        input_hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    def run(I,name,method,config,label,start_id='',initial_changes=None):
        before = time.perf_counter()
        try:
            R = module.solve(copy.deepcopy(I),method,copy.deepcopy(config))
        except NotImplementedError as exc:
            p.exit(2, f'{exc}\nروش {method} و توابع مورد نیاز آن را در submission.py تکمیل کنید.\n')
        except ValueError as exc:
            p.error(f'{name}, {method}: {exc}')
        elapsed = time.perf_counter()-before
        row = dict(instance=name,method=method,configuration=label,start_id=start_id,
                   seed=config.get('seed',''),initial_changes=initial_changes,
                   exact_optimum=certificates.get(name,{}).get('exact_optimum'),
                   status=R['status'],reason=R['reason'],seconds=round(elapsed,6),
                   **(R.get('metrics') or dict(hard_violations='',changed_exams='',cost='')),
                   **R['stats'])
        rows.append(row)
        return R

    def local_runs(I,name,starts):
        used[name] = copy.deepcopy(starts)
        for sid,start in starts.items():
            try:
                score = module.evaluate(copy.deepcopy(I),copy.deepcopy(start))
            except NotImplementedError as exc:
                p.exit(2, f'{exc}\nپیش از اجرای آزمایش، تابع evaluate را در submission.py تکمیل کنید.\n')
            except ValueError as exc:
                p.error(f'برنامه‌ی آغازین {sid} در {name} معتبر نیست: {exc}')
            if score['hard_violations'] != 0:
                p.error(f'برنامه‌ی آغازین مشترک {sid} در {name} یکی از قیدها را نقض می‌کند.')
            common = dict(initial_assignment=start,max_evaluations=settings['max_evaluations'])
            run(I,name,'hill_climbing',dict(common,seed=0),'strict',sid,score['changed_exams'])
            for seed in settings['seeds']:
                for label,alpha in settings['cooling'].items():
                    run(I,name,'simulated_annealing',dict(common,seed=seed,
                        temperature=len(I['exams'])+1,alpha=alpha,
                        min_temperature=settings['min_temperature']),label,sid,score['changed_exams'])

    for name in settings['main_instances']:
        I = read_instance(name)
        baseline = None
        for method in ['bt','bt_mrv','bt_fc','bt_mrv_fc']:
            R = run(I,name,method,dict(max_nodes=settings['max_nodes']),'controlled_2x2')
            if method == 'bt_mrv_fc' and R['status'] == 'SOLVED':
                baseline = R['assignment']
        if a.bonus:
            run(I,name,'bt_mrv_fc_ac3',dict(max_nodes=settings['max_nodes']),'bonus')
        if baseline is not None:
            local_runs(I,name,dict(baseline=baseline,**frozen[name]))
        print('کامل شد:', name, flush=True)
    name = '07_swap_trap.json'
    I = read_instance(name)
    start = json.loads((ROOT/'trap_start.json').read_text(encoding='utf-8'))
    local_runs(I,name,dict(trap=start))
    write_csv(a.output/'results.csv',rows)
    (a.output/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (a.output/'starts_used.json').write_text(json.dumps(used,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    make_summary(rows,a.output)
    meta = dict(term='پاییز ۱۴۰۵',quick=a.quick,bonus=a.bonus,run_count=len(rows),settings=settings,
                python=platform.python_version(),platform=platform.platform(),input_sha256=input_hashes,
                submission_sha256=hashlib.sha256(a.module.read_bytes()).hexdigest(),
                frozen_starts_sha256=hashlib.sha256((ROOT/'starts/local_starts.json').read_bytes()).hexdigest(),
                note='زمان اجرا به رایانه بستگی دارد. کیفیت برنامه‌ی امتحانات و درستی الگوریتم نیز در ارزیابی بررسی می‌شوند.')
    (a.output/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(rows)} اجرا ثبت شد. فایل خلاصه را باز کنید: {a.output / "summary.html"}')


if __name__ == '__main__':
    main()

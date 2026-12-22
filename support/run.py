"""Run one instance: python support/run.py support/instances/01_tutorial.json bt"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import submission


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('instance', type=Path)
    parser.add_argument('method', choices=['bt','bt_mrv','bt_fc','bt_mrv_fc','hill_climbing',
                                          'simulated_annealing','bt_mrv_fc_ac3'])
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--max-nodes', type=int, default=100000)
    parser.add_argument('--max-evaluations', type=int, default=10000)
    parser.add_argument('--temperature', type=float)
    parser.add_argument('--alpha', type=float, default=.995)
    parser.add_argument('--initial', type=Path, help='برنامه‌ی کامل در قالب JSON یا نتیجه‌ای دارای فیلد assignment')
    parser.add_argument('--trace', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    instance = json.loads(args.instance.read_text(encoding='utf-8'))
    config = dict(seed=args.seed, max_nodes=args.max_nodes, max_evaluations=args.max_evaluations,
                  alpha=args.alpha, trace=args.trace)
    if args.temperature is not None: config['temperature'] = args.temperature
    if args.initial:
        initial=json.loads(args.initial.read_text(encoding='utf-8'))
        if isinstance(initial, dict) and 'assignment' in initial:
            saved = initial['assignment']
            if saved is None or isinstance(saved, dict):
                initial = saved
        if not isinstance(initial, dict):
            parser.error('ورودی --initial باید برنامه‌ی کامل یا نتیجه‌ای دارای برنامه‌ی کامل باشد.')
        config['initial_assignment'] = initial
    start=time.perf_counter()
    try:
        result=submission.solve(instance,args.method,config)
    except NotImplementedError as exc:
        parser.exit(2,f'{exc}\nپیش از اجرای این دستور، توابع مورد نیاز را در submission.py تکمیل کنید.\n')
    except ValueError as exc:
        parser.error(str(exc))
    result['_repairlab'] = {'config': config}
    result['wall_seconds']=time.perf_counter()-start
    text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(text,encoding='utf-8')
        print('ذخیره شد:',args.output)
    else:print(text)


if __name__=='__main__':main()

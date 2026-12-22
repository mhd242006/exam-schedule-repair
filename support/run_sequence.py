"""CLI supplied to students; the sequence algorithm stays a TODO."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument('scenario',type=Path)
    p.add_argument('--module',type=Path,default=Path(__file__).resolve().parent.parent/'submission.py')
    p.add_argument('--output',type=Path,default=Path('results/sequence.json'))
    args=p.parse_args()
    case=json.loads(args.scenario.read_text(encoding='utf-8'))
    I=json.loads((args.scenario.parent/case['instance']).read_text(encoding='utf-8'))
    sys.path.insert(0,str(args.module.resolve().parent))
    spec=importlib.util.spec_from_file_location('sequence_candidate',args.module.resolve())
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    try:
        R=module.repair_sequence(I,case['closure_batches'],{**case['config'], 'trace': True})
    except NotImplementedError as exc:
        p.exit(2, f'{exc}\nتابع repair_sequence و توابع مورد نیاز آن را در submission.py تکمیل کنید.\n')
    except ValueError as exc:
        p.error(str(exc))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(R,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('ذخیره شد:',args.output)

if __name__=='__main__':main()

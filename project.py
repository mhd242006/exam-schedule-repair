"""Run the Project 2 tools with Python 3.10+ and the standard library."""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import webbrowser
import zipfile

ROOT=Path(__file__).resolve().parent
SUPPORT=ROOT/'support'
CASES={'tutorial':'01_tutorial.json','medium':'02_medium.json','challenging':'03_challenging.json',
       'chain':'04_precedence_chain.json','unsat':'05_unsat_nonempty.json','empty':'06_empty_domain.json',
       'trap':'07_swap_trap.json','restore':'08_backtrack_restore.json','single':'09_no_neighbors.json'}
METHODS=['bt','bt_mrv','bt_fc','bt_mrv_fc','hill_climbing','simulated_annealing','bt_mrv_fc_ac3']


def local_path(p):
    p=Path(p)
    return p if p.is_absolute() else ROOT/p


def load(path,name):
    sys.path.insert(0,str(ROOT));sys.path.insert(0,str(SUPPORT))
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def open_file(path):
    path=Path(path).resolve()
    print('در مرورگر باز کنید:',path)
    webbrowser.open(path.as_uri())


def run_tool(script,args):
    env=dict(os.environ)
    env['PYTHONIOENCODING']='utf-8'
    env['PYTHONPATH']=os.pathsep.join([str(ROOT),str(SUPPORT),env.get('PYTHONPATH','')])
    completed=subprocess.run([sys.executable,str(SUPPORT/script),*map(str,args)],cwd=ROOT,env=env)
    if completed.returncode:raise SystemExit(completed.returncode)


def pending():
    tree=ast.parse((ROOT/'submission.py').read_text(encoding='utf-8-sig'))
    stubs = set()
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body[1:] if ast.get_docstring(node) is not None else node.body
        if len(body) == 1 and isinstance(body[0], ast.Raise):
            exc = body[0].exc
            target = exc.func if isinstance(exc, ast.Call) else exc
            if isinstance(target, ast.Name) and target.id == 'NotImplementedError':
                stubs.add(node.name)
    return stubs


def check(stage):
    required={
      'model':['build_domains','pair_conflicts','evaluate'],
      'csp':['build_domains','pair_conflicts','evaluate','select_mrv','forward_check','solve'],
      'local':['build_domains','pair_conflicts','evaluate','evaluate_move','hill_step','choose_neighbor','accept_move','solve'],
      'all':['build_domains','pair_conflicts','evaluate','evaluate_move','select_mrv','forward_check','hill_step','choose_neighbor','accept_move','solve','repair_sequence']}
    stubs = pending()
    todo=[x for x in required[stage] if x in stubs]
    if todo:
        print('ابتدا این توابع را در submission.py تکمیل کنید:')
        for name in todo:print('  -',name)
        print(f'از تابع {todo[0]} شروع کنید و سپس python project.py check {stage} را دوباره اجرا کنید.')
        return 2
    tests=load(SUPPORT/'public_tests.py','repairlab_public_tests')
    model=['test_duration_and_closure','test_atomic_conflicts','test_objective_and_one_change_per_exam','test_evaluate_rejects_invalid_assignment']
    csp=['test_mrv_current_legal_values','test_forward_check_restoration','test_all_required_csp_modes','test_nonempty_unsat','test_budget_is_not_unsat']
    local=['test_hill_trap','test_sa_acceptance','test_neighbor_changes_one_exam','test_local_no_neighbors','test_move_matches_full_cost']
    names={'model':model,'csp':model+csp,'local':model+local,'all':model+csp+local+['test_sequence_reuses_last_timetable']}[stage]
    suite=unittest.TestSuite(tests.PublicTests(n) for n in names)
    if stage=='all':
        if not (ROOT/'student_tests.py').is_file():
            print('فایل student_tests.py کنار submission.py پیدا نشد. یک کپی از فایل خالی داخل بسته بگیرید و هشت آزمون بخش ۵ را در آن بنویسید.')
            return 2
        own=load(ROOT/'student_tests.py','repairlab_student_tests')
        own_tests=unittest.defaultTestLoader.loadTestsFromModule(own)
        count = own_tests.countTestCases()
        if count < 8:
            print(f'در student_tests.py تعداد {count} آزمون پیدا شد. برای هر موضوع بخش ۵ دو آزمون unittest بنویسید (در مجموع هشت آزمون).')
            return 2
        suite.addTests(own_tests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def run_case(args):
    source=SUPPORT/'instances'/CASES[args.case]
    output=local_path(args.output) if args.output else ROOT/'results'/(args.case+'_'+args.method+'.json')
    tool_args=[source,args.method,'--output',output,'--seed',args.seed,'--alpha',args.alpha,
               '--max-nodes',args.max_nodes,'--max-evaluations',args.max_evaluations]
    if not args.no_trace:tool_args+=['--trace']
    initial=args.initial
    if not initial and args.case=='trap' and args.method in ['hill_climbing','simulated_annealing']:
        initial=SUPPORT/'trap_start.json'
    if initial:tool_args+=['--initial',local_path(initial)]
    digest = hashlib.sha256((ROOT/'submission.py').read_bytes()).hexdigest()
    run_tool('run.py',tool_args)
    R=json.loads(output.read_text(encoding='utf-8'))
    R['_repairlab']=dict(kind='run', instance=json.loads(source.read_text(encoding='utf-8')),
                        method=args.method, config=R['_repairlab']['config'], trace_requested=not args.no_trace, submission_sha256=digest)
    output.write_text(json.dumps(R,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not args.no_trace:
        print('گام بعد: python project.py view' if not args.output else f'گام بعد: python project.py view "{output}"')


def view(result_path=None,open_browser=False):
    lab=load(SUPPORT/'lab.py','repairlab_viewer')
    if result_path:
        path=local_path(result_path)
    else:
        candidates=[]
        for p in (ROOT/'results').glob('*.json'):
            try:
                result = json.loads(p.read_text(encoding='utf-8'))
                meta = result.get('_repairlab') if isinstance(result, dict) else None
                if isinstance(meta, dict) and (meta.get('kind') == 'sequence' or lab.has_recording(result)):
                    candidates.append(p)
            except (OSError,ValueError):pass
        if not candidates:
            raise ValueError('هنوز اجرای قابل بازپخشی وجود ندارد. ابتدا اجرا کنید: python project.py run tutorial bt_mrv_fc')
        path=max(candidates,key=lambda p:p.stat().st_mtime_ns)
    R=json.loads(path.read_text(encoding='utf-8'))
    meta=R.get('_repairlab') if isinstance(R, dict) else None
    if not isinstance(meta, dict) or meta.get('kind') not in ('run', 'sequence'):
        raise ValueError('نتیجه را با دستور python project.py run یا python project.py sequence بسازید.')
    model=lab.load_module(ROOT/'submission.py');entries=[]
    if meta['kind']=='sequence':
        for stage in R['stages']:
            I=copy.deepcopy(meta['instance']);I['id']=str(I['id'])+'/stage-'+str(stage['index'])
            I['original_schedule']=stage['before'];I['closures']=stage['closures']
            selected=stage['selected_method']
            child=stage['baseline'] if selected in (None,'bt_mrv_fc') else stage[selected]
            entries.append(lab.build_entry(I,child,selected or 'bt_mrv_fc',model,'گام '+str(stage['index'])))
    else:
        if not lab.has_recording(R):
            raise ValueError('رویدادهای این اجرا ثبت نشده‌اند. آن را بدون گزینه‌ی --no-trace دوباره اجرا کنید.')
        entries=[lab.build_entry(meta['instance'],R,meta['method'],model)]
    output=path.with_suffix('.html');lab.render(entries,output,'اجرای دانشجو')
    if open_browser:
        open_file(output)
    else:
        print('فایل بازپخش:', output)
    return output


def sequence(args):
    name='01_successive.json' if args.case=='success' else '02_failure.json'
    scenario=SUPPORT/'scenarios'/name
    output=ROOT/'results'/('sequence_'+args.case+'.json')
    digest = hashlib.sha256((ROOT/'submission.py').read_bytes()).hexdigest()
    run_tool('run_sequence.py',[scenario,'--output',output])
    R=json.loads(output.read_text(encoding='utf-8'));case=json.loads(scenario.read_text(encoding='utf-8'))
    R['_repairlab']=dict(kind='sequence', scenario=case, trace_requested=True, instance=json.loads((scenario.parent/case['instance']).read_text(encoding='utf-8')),
                        submission_sha256=digest)
    output.write_text(json.dumps(R,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('گام بعد: python project.py view')


def validate_full_submission():
    main=ROOT/'results/experiments';meta_path=main/'metadata.json'
    metadata=json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.is_file() else None
    if not isinstance(metadata,dict) or metadata.get('quick') is not False:
        raise ValueError('ابتدا آزمایش کامل را اجرا کنید: python project.py experiment')
    digest = hashlib.sha256((ROOT/'submission.py').read_bytes()).hexdigest()
    experiment_command = 'python project.py experiment' + (' --bonus' if metadata.get('bonus') else '')
    expected_settings = json.loads((SUPPORT/'benchmark_config.json').read_text(encoding='utf-8'))
    if metadata.get('settings') != expected_settings:
        raise ValueError(f'تنظیمات آزمایش با تنظیمات پروژه فرق دارد. با فایل تنظیمات اصلی دوباره اجرا کنید: {experiment_command}')
    if metadata.get('submission_sha256') != digest:
        raise ValueError(f'آزمایش با نسخه‌ی فعلی submission.py اجرا نشده است. دوباره اجرا کنید: {experiment_command}')
    missing_experiment = [
        name for name in ('results.csv', 'results.json', 'summary.csv', 'summary.html',
                          'paired_cooling.csv', 'starts_used.json')
        if not (main/name).is_file()
    ]
    if missing_experiment:
        raise ValueError(f'این فایل‌های آزمایش پیدا نشدند. {experiment_command} را دوباره اجرا کنید. فایل‌ها: '
                         + ', '.join(missing_experiment))
    trap_start = json.loads((SUPPORT/'trap_start.json').read_text(encoding='utf-8'))
    recordings = [
        ('sequence_success.json', 'sequence success'),
        ('sequence_failure.json', 'sequence failure'),
        ('restore_bt_fc.json', 'run restore bt_fc'),
        ('trap_simulated_annealing.json', 'run trap simulated_annealing --seed 3'),
    ]
    required_traces = []
    for filename, command in recordings:
        path = ROOT/'results'/filename
        if not path.is_file():
            raise ValueError(f'فایل {filename} موجود نیست. اجرا کنید: python project.py {command}')
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise ValueError(f'فایل {filename} خوانده نمی‌شود. دوباره اجرا کنید: python project.py {command}') from exc
        if not isinstance(result, dict):
            raise ValueError(f'قالب نتیجه در {filename} درست نیست. دوباره اجرا کنید: python project.py {command}')
        record_meta = result.get('_repairlab')
        recorded_digest = record_meta.get('submission_sha256') if isinstance(record_meta, dict) else None
        if recorded_digest != digest:
            raise ValueError(f'فایل {filename} با نسخه‌ی قبلی submission.py ساخته شده است. '
                             f'دوباره اجرا کنید: python project.py {command}')
        if command.startswith('run '):
            _, case, method, *_ = command.split()
            instance = json.loads((SUPPORT/'instances'/CASES[case]).read_text(encoding='utf-8'))
            settings = record_meta.get('config')
            matches = (isinstance(settings, dict) and record_meta.get('kind') == 'run' and record_meta.get('instance') == instance
                       and record_meta.get('method') == method and settings.get('trace') is True
                       and settings.get('max_nodes') == 100000)
            if case == 'trap':
                matches = (matches and settings.get('seed') == 3 and settings.get('alpha') == 0.995
                           and settings.get('initial_assignment') == trap_start
                           and settings.get('max_evaluations') == 10000)
            if not matches:
                raise ValueError(f'تنظیمات ثبت‌شده در {filename} با اجرای خواسته‌شده تطبیق ندارد. اجرا کنید: python project.py {command}')
            if not result.get('trace'):
                raise ValueError(f'رویدادها در {filename} ثبت نشده‌اند. اجرا کنید: python project.py {command}')
            required_traces.append(path)
        else:
            scenario_name = '01_successive.json' if command.endswith('success') else '02_failure.json'
            scenario_path = SUPPORT/'scenarios'/scenario_name
            scenario = json.loads(scenario_path.read_text(encoding='utf-8'))
            instance = json.loads((scenario_path.parent/scenario['instance']).read_text(encoding='utf-8'))
            if (record_meta.get('kind') != 'sequence' or record_meta.get('instance') != instance
                    or record_meta.get('scenario') != scenario or record_meta.get('trace_requested') is not True):
                raise ValueError(f'برای ثبت گام‌های این سناریو دوباره اجرا کنید: python project.py {command}')
    if check('all') != 0:
        raise ValueError('پیش از ساخت فایل تحویل، همه‌ی آزمون‌ها باید موفق باشند. اجرا کنید: python project.py check all')
    for p in required_traces:
        view(p)


def pack(student_id=None, partial=False):
    if not (ROOT/'members.json').is_file():
        raise ValueError('از members.example.json یک کپی با نام members.json کنار project.py بگیرید و مشخصات اعضا را در آن وارد کنید.')
    required=['submission.py']
    if not partial: required.append('student_tests.py')
    for name in required:
        if not (ROOT/name).is_file():raise ValueError(f'فایل {name} پیدا نشد. بخش ۷ فایل Project_02.pdf را ببینید.')
    manifest=json.loads((ROOT/'members.json').read_text(encoding='utf-8-sig'))
    members=manifest.get('members') if isinstance(manifest,dict) else None
    if not isinstance(members, list) or not 1 <= len(members) <= 2:
        raise ValueError('مشخصات یک یا دو نفر را در members.json وارد کنید.')
    member_ids = []
    for member in members:
        if not isinstance(member, dict) or not isinstance(member.get('name'), str) or not member['name'].strip():
            raise ValueError('نام و نام خانوادگی هر عضو را در members.json وارد کنید.')
        sid = member.get('student_id')
        if not isinstance(sid, str) or len(sid) != 10 or not sid.isascii() or not sid.isdigit():
            raise ValueError('در members.json، هر شماره‌ی ده‌رقمی را با رقم انگلیسی و داخل گیومه بنویسید.')
        if sid in member_ids:
            raise ValueError('شماره‌های دانشجویی واردشده در members.json باید متفاوت باشند.')
        member_ids.append(sid)
    if student_id is not None:
        if student_id not in member_ids:
            raise ValueError('شماره‌ی واردشده در --student-id باید متعلق به یکی از اعضای members.json باشد.')
        member_ids.remove(student_id)
        member_ids.insert(0, student_id)
    if not partial:
        validate_full_submission()
    destination = ROOT / ('AI-02-' + '-'.join(member_ids) + '.zip')
    with tempfile.NamedTemporaryFile(dir=ROOT, prefix='.'+destination.stem+'-', suffix='.tmp',delete=False) as temp:
        temp_path=Path(temp.name)
    try:
        with zipfile.ZipFile(temp_path,'w',zipfile.ZIP_DEFLATED) as z:
            if partial:
                z.comment = b'AI-02 partial submission'
            for folder,dirs,files in os.walk(ROOT):
                parent=Path(folder)
                dirs[:]=sorted(d for d in dirs if not d.startswith('.') and d!='__pycache__'
                               and not (parent/d).is_symlink() and not (parent/d/'pyvenv.cfg').is_file()
                               and parent/d!=ROOT/'results/smoke')
                for name in sorted(files):
                    p=parent/name
                    if name.startswith('.') or p.is_symlink() or p.suffix.lower() in ('.zip','.tmp','.pyc'):
                        continue
                    z.write(p,p.relative_to(ROOT))
        temp_path.replace(destination)
    finally:
        temp_path.unlink(missing_ok=True)
    if partial:
        print('تحویل ناقص ساخته شد. کامل بودن آزمون‌ها و خروجی‌ها بررسی نشده است.')
    print('فایل تحویل:', destination)


def main():
    p=argparse.ArgumentParser(description='ابزار اجرای پروژه‌ی دوم. از خواندن Project_02.pdf شروع کنید.')
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('demo',help='باز کردن دمو در مرورگر')
    c=sub.add_parser('check',help='اجرای آزمون‌های یک بخش پروژه');c.add_argument('stage',choices=['model','csp','local','all'],nargs='?',default='all')
    r=sub.add_parser('run',help='ثبت اجرای یک نمونه');r.add_argument('case',choices=list(CASES));r.add_argument('method',choices=METHODS)
    r.add_argument('--initial');r.add_argument('--seed',type=int,default=0);r.add_argument('--alpha',type=float,default=.995)
    r.add_argument('--max-nodes',type=int,default=100000);r.add_argument('--max-evaluations',type=int,default=10000)
    r.add_argument('--no-trace',action='store_true');r.add_argument('--output')
    v=sub.add_parser('view',help='ساخت بازپخش از یک نتیجه‌ی ذخیره‌شده');v.add_argument('result',nargs='?');v.add_argument('--open',action='store_true')
    e=sub.add_parser('experiment',help='اجرای آزمایش مقایسه‌ای');e.add_argument('--quick',action='store_true');e.add_argument('--bonus',action='store_true')
    q=sub.add_parser('sequence',help='اجرای سناریوی تعطیلی پیاپی');q.add_argument('case',choices=['success','failure'])
    k=sub.add_parser('pack',help='ساخت ZIP تحویل با شماره‌های دانشجویی members.json')
    k.add_argument('--partial', action='store_true', help='ساخت فایل تحویل از کار انجام‌شده، حتی اگر بعضی بخش‌ها کامل نباشند')
    k.add_argument('--student-id',help=argparse.SUPPRESS)
    args=p.parse_args()
    try:
        if args.action=='demo':open_file(ROOT/'Demo.html')
        elif args.action=='check':raise SystemExit(check(args.stage))
        elif args.action=='run':run_case(args)
        elif args.action=='view':view(args.result,args.open)
        elif args.action=='sequence':sequence(args)
        elif args.action=='pack':pack(args.student_id, args.partial)
        elif args.action=='experiment':
            target=ROOT/'results'/('smoke' if args.quick else 'experiments')
            flags=['--output',target]+(['--quick'] if args.quick else [])+(['--bonus'] if args.bonus else [])
            run_tool('benchmark.py',flags)
    except (OSError,ValueError,NotImplementedError) as exc:p.exit(2,str(exc)+'\n')


if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):
            stream.reconfigure(encoding='utf-8',errors='replace')
    main()

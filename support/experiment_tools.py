"""Report aggregation only: no CSP or local-search solver."""
from __future__ import annotations
from collections import defaultdict
import csv
import html
import json
from pathlib import Path
import statistics


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def aggregate(rows):
    groups = defaultdict(list)
    for r in rows:
        if r['method'] in ('hill_climbing', 'simulated_annealing'):
            groups[(r['instance'], r['start_id'], r['method'], r['configuration'])].append(r)
    out = []
    for (instance, start, method, setting), runs in sorted(groups.items()):
        valid = [r for r in runs if r['status'] == 'SOLVED' and r['hard_violations'] == 0]
        values = [r['changed_exams'] for r in valid]
        optimum = runs[0].get('exact_optimum')
        row = dict(instance=instance, start_id=start, method=method, configuration=setting,
                   runs=len(runs), feasible_runs=len(valid), feasible_rate=len(valid)/len(runs),
                   initial_changes=runs[0]['initial_changes'], exact_optimum=optimum)
        evaluations=[r['objective_evaluations'] for r in runs if type(r.get('objective_evaluations')) is int]
        if evaluations:
            row.update(mean_evaluations=statistics.mean(evaluations),min_evaluations=min(evaluations),
                       max_evaluations=max(evaluations))
        row['stop_reasons']='; '.join(reason+':'+str(sum(r.get('reason','unknown')==reason for r in runs))
                                     for reason in sorted({r.get('reason','unknown') for r in runs}))
        if values:
            row.update(mean_changes=statistics.mean(values), median_changes=statistics.median(values),
                       std_changes=statistics.pstdev(values), best_changes=min(values),
                       worst_changes=max(values), mean_improvement=statistics.mean(
                           r['initial_changes']-r['changed_exams'] for r in valid))
        if optimum is not None:
            row['optimal_hits'] = sum(r['changed_exams'] == optimum for r in valid)
            row['optimal_rate'] = row['optimal_hits']/len(runs)
        out.append(row)
    pairs = defaultdict(dict)
    for r in rows:
        if r['method'] == 'simulated_annealing':
            pairs[(r['instance'], r['start_id'], r['seed'])][r['configuration']] = r
    by_start = defaultdict(list)
    for (instance, start, seed), pair in pairs.items():
        if set(pair) == {'fast', 'slow'} and all(r['status'] == 'SOLVED' and r['hard_violations'] == 0 for r in pair.values()):
            by_start[(instance, start)].append(pair['fast']['changed_exams']-pair['slow']['changed_exams'])
    paired = [dict(instance=i,start_id=s,comparable_pairs=len(ds),slow_better=sum(d>0 for d in ds),
                   equal=sum(d==0 for d in ds),fast_better=sum(d<0 for d in ds),
                   mean_fast_minus_slow=statistics.mean(ds)) for (i,s),ds in sorted(by_start.items())]
    return out, paired


def make_summary(rows, output):
    output = Path(output)
    summary, paired = aggregate(rows)
    write_csv(output/'summary.csv', summary)
    write_csv(output/'paired_cooling.csv', paired)
    csp = [r for r in rows if r['method'].startswith('bt')]
    payload=json.dumps(dict(summary=summary,paired=paired,csp=csp),ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    template=(Path(__file__).resolve().parent/'report_template.html').read_text(encoding='utf-8')
    (output/'summary.html').write_text(template.replace('__REPORT_DATA__',payload).replace('href="results.csv"','href="quality.csv"' if (output/'quality.csv').exists() and not (output/'results.csv').exists() else 'href="results.csv"'),encoding='utf-8')
    return summary, paired

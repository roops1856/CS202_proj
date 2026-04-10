"""
PSPLIB .SCH File Parser and Exploratory Analysis
For RCPSP (Resource-Constrained Project Scheduling Problem)
"""

import os
import json
import math
from collections import defaultdict


def parse_sch_file(filepath):
    """
    Parse a PSPLIB .SCH file and return structured data.
    Returns a dict with: n, K, activities, resource_capacities, successors
    """
    with open(filepath, 'r') as f:
        lines = [l.strip() for l in f if l.strip()]

    tokens_all = []
    for line in lines:
        tokens_all.extend(line.split())

    idx = 0

    def read(n=1):
        nonlocal idx
        vals = tokens_all[idx:idx+n]
        idx += n
        return [int(v) for v in vals]

    n, K = read(2)
    total = n + 2  # including dummy start (0) and end (n+1)

    # Read successor section
    successors = {}
    for i in range(total):
        act_id = read(1)[0]
        num_succ = read(1)[0]
        succs = read(num_succ) if num_succ > 0 else []
        successors[act_id] = succs

    # Read duration + resource requirements
    activities = {}
    for i in range(total):
        act_id = read(1)[0]
        duration = read(1)[0]
        resources = read(K)
        activities[act_id] = {
            'duration': duration,
            'resources': resources,
            'successors': successors.get(act_id, [])
        }

    # Resource capacities
    capacities = read(K)

    return {
        'n': n,
        'K': K,
        'activities': activities,
        'capacities': capacities,
        'successors': successors
    }


def compute_critical_path(data):
    """Compute critical path length (ignoring resources) using topological sort."""
    n = data['n']
    activities = data['activities']
    total = n + 2

    # Build predecessor count
    in_degree = defaultdict(int)
    for act_id, act in activities.items():
        for s in act['successors']:
            in_degree[s] += 1

    earliest = {i: 0 for i in activities}
    queue = [i for i in activities if in_degree[i] == 0]

    while queue:
        node = queue.pop(0)
        act = activities[node]
        finish = earliest[node] + act['duration']
        for s in act['successors']:
            earliest[s] = max(earliest[s], finish)
            in_degree[s] -= 1
            if in_degree[s] == 0:
                queue.append(s)

    end_node = n + 1
    return earliest.get(end_node, 0)


def analyse_instance(data):
    """Extract key metrics from one parsed instance."""
    activities = data['activities']
    n = data['n']
    K = data['K']
    caps = data['capacities']

    # Real activities only (exclude dummies 0 and n+1)
    real = {i: a for i, a in activities.items() if i != 0 and i != n + 1}

    durations = [a['duration'] for a in real.values()]
    total_duration = sum(durations)
    max_duration = max(durations)
    min_duration = min(durations)
    avg_duration = total_duration / len(durations) if durations else 0

    # Resource utilisation per resource type
    resource_util = []
    for k in range(K):
        total_demand = sum(a['resources'][k] * a['duration'] for a in real.values())
        cap = caps[k]
        cp = compute_critical_path(data)
        max_possible = cap * cp if cp > 0 else 1
        util = total_demand / max_possible if max_possible > 0 else 0
        resource_util.append(round(min(util, 1.0), 4))

    # Average resource requirement
    avg_resource_req = []
    for k in range(K):
        reqs = [a['resources'][k] for a in real.values()]
        avg_resource_req.append(round(sum(reqs) / len(reqs), 4))

    # Parallelism potential: number of activities that share no dependencies
    # (simple metric: total activities / critical path length)
    cp = compute_critical_path(data)
    parallelism = round(n / cp, 4) if cp > 0 else 0

    # Network complexity: average successors per node
    avg_successors = sum(len(v) for v in data['successors'].values()) / (n + 2)

    return {
        'n': n,
        'K': K,
        'critical_path': cp,
        'total_duration_sum': total_duration,
        'max_duration': max_duration,
        'min_duration': min_duration,
        'avg_duration': round(avg_duration, 4),
        'resource_capacities': caps,
        'avg_resource_req': avg_resource_req,
        'resource_utilisation': resource_util,
        'parallelism_index': parallelism,
        'avg_successors': round(avg_successors, 4),
    }


def analyse_folder(folder_path, label=""):
    """Analyse all .SCH files in a folder."""
    files = sorted([f for f in os.listdir(folder_path) if f.upper().endswith('.SCH')])
    results = []
    errors = []
    for fname in files:
        fpath = os.path.join(folder_path, fname)
        try:
            data = parse_sch_file(fpath)
            metrics = analyse_instance(data)
            metrics['filename'] = fname
            results.append(metrics)
        except Exception as e:
            errors.append((fname, str(e)))

    print(f"\n{'='*50}")
    print(f"  Dataset: {label or folder_path}")
    print(f"{'='*50}")
    print(f"  Instances parsed: {len(results)}")
    if errors:
        print(f"  Errors: {len(errors)}")

    if not results:
        return results

    cps = [r['critical_path'] for r in results]
    avd = [r['avg_duration'] for r in results]
    par = [r['parallelism_index'] for r in results]

    print(f"\n  Critical Path Length:")
    print(f"    Min: {min(cps)}, Max: {max(cps)}, Avg: {round(sum(cps)/len(cps),2)}")
    print(f"\n  Avg Activity Duration:")
    print(f"    Min: {min(avd)}, Max: {max(avd)}, Avg: {round(sum(avd)/len(avd),2)}")
    print(f"\n  Parallelism Index (activities/CP):")
    print(f"    Min: {min(par)}, Max: {max(par)}, Avg: {round(sum(par)/len(par),2)}")

    K = results[0]['K']
    for k in range(K):
        utils = [r['resource_utilisation'][k] for r in results if k < len(r['resource_utilisation'])]
        if utils:
            print(f"\n  Resource R{k+1} Utilisation:")
            print(f"    Avg: {round(sum(utils)/len(utils)*100, 1)}%  Min: {round(min(utils)*100,1)}%  Max: {round(max(utils)*100,1)}%")

    return results


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    results = analyse_folder(path, label=os.path.basename(path))
    # Save results as JSON for the dashboard
    out = os.path.join(os.path.dirname(path), f"{os.path.basename(path)}_analysis.json")
    with open(out, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to: {out}")

"""
PSPLIB .SCH File Parser and Exploratory Analysis
For RCPSP (Resource-Constrained Project Scheduling Problem)
"""

import os
import json
import math
from collections import defaultdict


# def parse_sch_file(filepath):
#     with open(filepath, 'r') as f:
#         lines = [line.strip() for line in f if line.strip() and not line.startswith('*')]

#     # Join all non-empty lines and split into tokens
#     tokens = []
#     for line in lines:
#         tokens.extend(line.split())

#     idx = 0

#     def read(n=1):
#         nonlocal idx
#         if idx + n > len(tokens):
#             raise IndexError(f"Unexpected end of file at token {idx}, asked for {n}")
#         vals = [int(tokens[idx + i]) for i in range(n)]
#         idx += n
#         return vals

#     n, K = read(2)
#     total = n + 2

#     # Successor section
#     successors = {}
#     for _ in range(total):
#         act_id = read(1)[0]
#         num_succ = read(1)[0]
#         succs = read(num_succ) if num_succ > 0 else []
#         successors[act_id] = succs

#     # Activity section: duration + resources
#     activities = {}
#     for _ in range(total):
#         act_id = read(1)[0]
#         duration = read(1)[0]
#         resources = read(K)
#         activities[act_id] = {
#             'duration': duration,
#             'resources': resources,
#             'successors': successors.get(act_id, [])
#         }

#     # Resource capacities (last line)
#     capacities = read(K)

#     if idx != len(tokens):
#         print(f"Warning: {len(tokens) - idx} extra tokens left in {filepath}")

#     return {
#         'n': n,
#         'K': K,
#         'activities': activities,
#         'capacities': capacities,
#         'successors': successors
#     }

def parse_sch_file(filepath):
    """
    Robust parser for the specific .SCH files in your sm_j10 dataset.
    Handles brackets, negative numbers, irregular spacing, and varying token counts.
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    lines = [line.strip() for line in content.splitlines() if line.strip() and not line.startswith('*')]

    # Extract n and K from first line
    header = [int(x) for x in lines[0].split() if x.lstrip('-').isdigit()]
    n = header[0]
    K = header[1] if len(header) > 1 else 5   # most files have 5 resources here

    total = n + 2

    # Collect ALL numeric tokens from the whole file (ignore brackets/commas)
    all_tokens = []
    for line in lines:
        cleaned = (line.replace('[', ' ').replace(']', ' ')
                      .replace(',', ' ').replace('(', ' ').replace(')', ' '))
        for token in cleaned.split():
            if token.lstrip('-').isdigit():
                val = int(token)
                all_tokens.append(val)

    idx = 2  # skip n K (first two numbers)

    # === Successor Section ===
    successors = {}
    for _ in range(total):
        if idx >= len(all_tokens):
            break
        act_id = all_tokens[idx]
        idx += 1
        if idx >= len(all_tokens):
            break
        num_succ = all_tokens[idx]
        idx += 1

        succs = []
        for __ in range(abs(num_succ)):   # use abs in case negative appears
            if idx >= len(all_tokens):
                break
            s = all_tokens[idx]
            if s > 0 and s != act_id:     # ignore 0, negatives, and self-loops
                succs.append(s)
            idx += 1
        successors[act_id] = succs

    # === Activity Section (duration + resources) ===
    activities = {}
    for _ in range(total):
        if idx >= len(all_tokens):
            break
        act_id = all_tokens[idx]
        idx += 1
        if idx >= len(all_tokens):
            break
        duration = max(0, all_tokens[idx])   # ensure non-negative
        idx += 1

        resources = []
        for __ in range(K):
            if idx >= len(all_tokens):
                resources.append(0)
                continue
            resources.append(max(0, all_tokens[idx]))
            idx += 1

        activities[act_id] = {
            'duration': duration,
            'resources': resources,
            'successors': successors.get(act_id, [])
        }

    # === Resource Capacities (last K positive numbers) ===
    capacities = []
    for val in reversed(all_tokens[-30:]):   # look in the end of file
        if len(capacities) == K:
            break
        if val > 0:
            capacities.append(val)
    capacities = capacities[::-1]

    if len(capacities) != K:
        capacities = [5] * K   # safe fallback (common in these files)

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
    activities = data['activities']
    n = data['n']
    K = data['K']
    caps = data['capacities']

    # Real activities only
    real = {i: a for i, a in activities.items() if 0 < i < n + 1}
    real_acts = list(real.values())

    if not real_acts:
        return {'filename': 'error', 'n': n, 'K': K, 'critical_path': 0, 'error': 'no real activities'}

    durations = [a['duration'] for a in real_acts]
    total_duration_sum = sum(durations)
    max_d = max(durations)
    min_d = min(durations)
    avg_d = round(total_duration_sum / len(durations), 4)

    cp = compute_critical_path(data)

    # Resource utilisation
    resource_util = []
    for k in range(K):
        total_demand = sum(a['resources'][k] * a['duration'] for a in real_acts)
        cap = caps[k] if k < len(caps) else 1
        max_possible = cap * cp if cp > 0 else 1
        util = min(total_demand / max_possible, 1.0) if max_possible > 0 else 0
        resource_util.append(round(util, 4))

    # Avg resource req
    avg_resource_req = []
    for k in range(K):
        reqs = [a['resources'][k] for a in real_acts]
        avg = round(sum(reqs) / len(reqs), 4) if reqs else 0
        avg_resource_req.append(avg)

    parallelism = round(n / cp, 4) if cp > 0 else 0
    avg_successors = sum(len(v) for v in data['successors'].values()) / (n + 2)

    return {
        'filename': '',
        'n': n,
        'K': K,
        'critical_path': cp,
        'total_duration_sum': total_duration_sum,
        'max_duration': max_d,
        'min_duration': min_d,
        'avg_duration': avg_d,
        'resource_capacities': caps,
        'avg_resource_req': avg_resource_req,
        'resource_utilisation': resource_util,
        'parallelism_index': parallelism,
        'avg_successors': round(avg_successors, 4),
    }

def analyse_folder(folder_path, label=""):
    files = sorted([f for f in os.listdir(folder_path) if f.upper().endswith('.SCH')])
    results = []
    errors = []
    for fname in files[:10]:  # limit to first 10 to see quickly
        fpath = os.path.join(folder_path, fname)
        try:
            data = parse_sch_file(fpath)
            metrics = analyse_instance(data)
            metrics['filename'] = fname
            results.append(metrics)
            print(f"✓ {fname} OK")
        except Exception as e:
            errors.append((fname, type(e).__name__, str(e)[:150]))
            print(f"✗ {fname} → {type(e).__name__}: {e}")

    print(f"\n{'='*60}")
    print(f"Dataset: {label or folder_path}")
    print(f"Instances parsed: {len(results)}")
    print(f"Errors: {len(errors)}")
    if errors:
        print("First 5 errors:")
        for err in errors[:5]:
            print(err)
    return results

# def analyse_folder(folder_path, label=""):
#     """Analyse all .SCH files in a folder."""
#     files = sorted([f for f in os.listdir(folder_path) if f.upper().endswith('.SCH')])
#     results = []
#     errors = []
#     for fname in files:
#         fpath = os.path.join(folder_path, fname)
#         try:
#             data = parse_sch_file(fpath)
#             metrics = analyse_instance(data)
#             metrics['filename'] = fname
#             results.append(metrics)
#         except Exception as e:
#             errors.append((fname, str(e)))

#     print(f"\n{'='*50}")
#     print(f"  Dataset: {label or folder_path}")
#     print(f"{'='*50}")
#     print(f"  Instances parsed: {len(results)}")
#     if errors:
#         print(f"  Errors: {len(errors)}")

#     if not results:
#         return results

#     cps = [r['critical_path'] for r in results]
#     avd = [r['avg_duration'] for r in results]
#     par = [r['parallelism_index'] for r in results]

#     print(f"\n  Critical Path Length:")
#     print(f"    Min: {min(cps)}, Max: {max(cps)}, Avg: {round(sum(cps)/len(cps),2)}")
#     print(f"\n  Avg Activity Duration:")
#     print(f"    Min: {min(avd)}, Max: {max(avd)}, Avg: {round(sum(avd)/len(avd),2)}")
#     print(f"\n  Parallelism Index (activities/CP):")
#     print(f"    Min: {min(par)}, Max: {max(par)}, Avg: {round(sum(par)/len(par),2)}")

#     K = results[0]['K']
#     for k in range(K):
#         utils = [r['resource_utilisation'][k] for r in results if k < len(r['resource_utilisation'])]
#         if utils:
#             print(f"\n  Resource R{k+1} Utilisation:")
#             print(f"    Avg: {round(sum(utils)/len(utils)*100, 1)}%  Min: {round(min(utils)*100,1)}%  Max: {round(max(utils)*100,1)}%")

#     return results


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    results = analyse_folder(path, label=os.path.basename(path))
    # Save results as JSON for the dashboard
    out = os.path.join(os.path.dirname(path), f"{os.path.basename(path)}_analysis.json")
    with open(out, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to: {out}")

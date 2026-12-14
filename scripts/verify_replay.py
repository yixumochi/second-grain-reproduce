"""Verify a frozen allocation and optionally reconcile a companion website checkout."""
import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

code = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(code / "baseline/src"))
from timber_baseline.replay import load_case, build_stage, validate


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def run(command, root=code):
    result = subprocess.run(command, cwd=root, capture_output=True)
    if result.returncode:
        raise RuntimeError((result.stdout+result.stderr).decode('utf8',errors='replace')[-1700:])
    return result.stdout


def reconcile_site(site):
    public = read(site/'showcase/assets/research.json')
    shelter = read(site/'showcase/assets/ai-process/process.json')['shelter']
    ledger = read(site/'assets/update/allocation.json')
    summary=public['c1']['summary']
    assert shelter['allocationId']==ledger['run_id']==public['c1']['run_id']==summary['run_id']
    assert shelter['geometryId']==ledger['geometry_revision']
    assert shelter['notStructurallyVerified'] is True
    bars=ledger['cut_bars']
    assert len(set(b['stock_id'] for b in bars))==len(bars)==shelter['sourceBars']==summary['selected_bars']
    pieces=[p for b in bars for p in b['pieces']]
    lookup={p['part_id']:p for p in pieces}
    assert len(lookup)==len(pieces)
    assert (len(bars), len(pieces)) == (87, 156)
    assert all(p['stock_id']==bar['stock_id'] for bar in bars for p in bar['pieces'])
    members=read(site/'assets/analysis/members.json')['members']
    used={m['member_id'] for m in members}
    assert len(used)==len(members)==summary['parts']==shelter['parts']
    surplus={p['part_id'] for p in ledger['surplus_parts']}
    assert surplus == {'113677_001::P02'}
    assert used.isdisjoint(surplus) and set(lookup)==used|surplus
    assert len(surplus)==summary['surplus_parts']
    for m in members:
        row=lookup[m['member_id']]
        assert all(m[k]==row[k] for k in ['stock_id','material_id'])
        assert m['parent_member_id']==row['member_id']
    assert len({m['parent_member_id'] for m in members})==summary['allocated_members']
    archive=read(code/'audit/dataset_qa.json')
    assert (archive['listings'],archive['images'])==(public['counts']['materials'],public['counts']['photos'])
    return dict(allocation=shelter['allocationId'],geometry=shelter['geometryId'],stock=len(bars),
        cuts=len(pieces),surplus=sorted(surplus),assigned_parts=len(used),parents=summary['allocated_members'],
        example=members[0]['member_id'],material_count=archive['listings'],photo_count=archive['images'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, help='Path to second-grain-timber')
    parser.add_argument('--samples', action='store_true', help='Prepare the three bundled galleries with Pillow')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run with assertions enabled, without -O.')
    out = dict(python=platform.python_version())
    if args.site:
        out['published'] = reconcile_site(args.site)
    with TemporaryDirectory() as tmp:
        base=Path(tmp)
        for script,folder in [('baseline/run.py','replay'),('baseline/run_changes.py','changes')]:
            run([sys.executable,script,'--output',str(base/folder)])
        proof=read(base/'replay/verification.json')
        assert proof['engineering_approval']=='UNKNOWN'
        assert (proof['metrics']['added_members'], proof['metrics']['stock_sources']) == (15, 10)
        assert Counter(row['status'] for row in proof['checks']) == {'PASS':10, 'UNKNOWN':5}
        assert proof['accepted_for_offline_replay'] and not proof['approved_for_construction']
        assert all(proof['historical_replay_comparison'].values())
        out['offline']=dict(counts=dict(Counter(r['status'] for r in proof['checks'])),metrics=proof['metrics'],
            engineering_approval=proof['engineering_approval'])
        out['scenarios']={}
        for scenario,status in [('shortened','REALLOCATED'),('missing_endpoint','NEEDS_EVIDENCE'),('coordinate_only','UNCHANGED')]:
            report=read(base/'changes'/scenario/'report.json')
            assert report['status']==status and not report['solver_executed']
            out['scenarios'][scenario]=status
            if scenario=='shortened':
                assert report['analysis_status']=='REQUIRES_NEW_SOLVE' and not report['historical_solver_values_reused']
                assert report['unchanged_member_count']==14 and len(report['member_changes'])==1
                c=report['member_changes'][0]
                out['change']={k:c[k]['source_stock_instance_id'] for k in ['before','after']}
                out['change']['excess_mm']=round(c['before']['source_interval_mm'][1]-report['event']['length_mm'],6)
                assert out['change']['excess_mm']==10
                assert report['locked_assignments_preserved'] and report['existing_physical_cuts_preserved']
        if args.samples:
            run([sys.executable,'scripts/run_batch.py','--prepare-only','--ids','117692','120235','111575','--output',str(base/'prep')])
            rows=read(base/'prep/batch_summary.json')['records']
            assert len(rows)==3
            out['prepared']={}
            for key,row in rows.items():
                page=base/'prep'/row['report']
                assert page.is_file() and row['status']=='PREPARED_NOT_RUN'
                assert read(page.parent/'grade_hypothesis.json')['formal_grade']=='UNKNOWN'
                out['prepared'][key]=len(list((page.parent/'previews').glob('*.jpg')))
            assert out['prepared'] == {'117692': 4, '120235': 3, '111575': 3}
    samples=[]
    for i in range(6):
        t=time.perf_counter()
        inputs,historical,manifest=load_case(code/'baseline/case')
        t1=time.perf_counter()
        stage=build_stage(inputs,manifest['transaction_id'])
        t2=time.perf_counter()
        report=validate(inputs,stage,historical,manifest)
        t3=time.perf_counter()
        assert report['accepted_for_offline_replay']
        if i:samples.append([round(1000*(b-a),3) for a,b in [(t,t1),(t1,t2),(t2,t3),(t,t3)]])
    out['benchmark']={'columns_ms':['load','build','validate','combined'],'samples':samples,
                      'median_ms':[statistics.median(col) for col in zip(*samples)]}
    out['offline']['transaction']=manifest['transaction_id']
    out['offline']['snapshot_listings']=len(read(code/'baseline/case/inputs/inventory.json')['listings'])
    print(json.dumps(out,indent=2))


if __name__=='__main__':
    main()

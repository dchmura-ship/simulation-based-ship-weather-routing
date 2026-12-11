"""Interrupt a real smoke subprocess after its first atomic task result."""
import copy,json,subprocess,time,sys
from common import ROOT,config,atomic_json
from experiment import identity,read_result,task_plan
def main():
    c=copy.deepcopy(config()); c['output_dir']='validation_results'; manifest=json.loads((ROOT/'data/manifest.json').read_text()); cfg=ROOT/'audit/resume_test_config.json'; atomic_json(cfg,c)
    out=ROOT/c['output_dir']/identity(c,manifest)[:12]/'smoke_w1'; out.mkdir(parents=True,exist_ok=True)
    command=[sys.executable,str(ROOT/'experiment.py'),'smoke','--workers','1','--config',str(cfg)]
    log=ROOT/'audit/resume_test.log'
    with log.open('w',encoding='utf8') as stream:
        process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+90
        while not list(out.glob('*.json.gz')) and process.poll() is None and time.monotonic()<deadline: time.sleep(.1)
        if process.poll() is None: process.terminate(); process.wait(timeout=20)
        complete=list(out.glob('*.json.gz')); before={p.name:p.stat().st_mtime_ns for p in complete}
        assert complete,'No checkpoint before interruption'
        completed_ids={read_result(p)['task']['task_id'] for p in complete}
        next_task=next(t for t in task_plan(c,manifest,'smoke') if t['task_id'] not in completed_ids)
        corrupt=out/(next_task['task_id']+'.json.gz'); corrupt.write_bytes(b'incomplete gzip')
        # An orphan temporary file must never count as complete.
        (out/'orphan.json.tmp').write_text('partial')
        subprocess.run([sys.executable,str(ROOT/'experiment.py'),'resume','--resume-mode','smoke','--workers','1','--config',str(cfg)],stdout=stream,stderr=subprocess.STDOUT,check=True)
    after=list(out.glob('*.json.gz'))
    assert len(after)==7 and all(read_result(p)['complete'] for p in after)
    assert all((out/name).stat().st_mtime_ns==mtime for name,mtime in before.items())
    atomic_json(ROOT/'audit/resume_validation.json',{'status':'passed','actual_subprocess_terminated':True,'complete_before':len(before),'complete_after':len(after),'complete_files_preserved':True,'corrupt_result_recomputed':True,'orphan_tmp_ignored':True,'config_hash':identity(c,manifest)})
    print('Actual interruption/resume/corrupt-file test passed')
if __name__=='__main__': main()

import argparse
from pathlib import Path
from exp2.common import load_config

def main():
    ap=argparse.ArgumentParser(description='Baltic AIS Exp2, reference-vessel algorithm comparison')
    ap.add_argument('command',choices=['prepare','test','smoke','pilot','full','report','auto','scaling'])
    ap.add_argument('--config',default=str(Path(__file__).parent/'config.json'))
    ap.add_argument('--prepared',default=str(Path(__file__).parent/'prepared'))
    ap.add_argument('--out',default=None)
    ap.add_argument('--reuse-ais',default=None,help='Explicit previously filtered Danish CSV; recorded as cache reuse')
    ap.add_argument('--resume',action='store_true',help='Resume the exact --out run; completed jobs are hash-verified')
    args=ap.parse_args();config=load_config(args.config)
    if args.command=='prepare':
        from exp2.data import prepare
        prepare(config,args.prepared,args.reuse_ais)
    elif args.command=='test':
        from exp2.tests import run_tests
        run_tests(Path(args.out or Path(__file__).parent/'validation'))
    elif args.command=='report':
        from exp2.report import report
        if not args.out:ap.error('--out must name the existing run directory')
        report(Path(args.out))
    elif args.command=='auto':
        from exp2.runner import auto
        auto(config,Path(args.prepared))
    elif args.command=='scaling':
        from exp2.scaling import standalone
        if not args.out:ap.error('--out required for scaling output/checkpoints')
        standalone(config,Path(args.prepared),Path(args.out))
    else:
        from exp2.runner import execute
        if args.resume and not args.out:ap.error('--resume requires --out')
        execute(config,Path(args.prepared),args.command,Path(args.out) if args.out else None,resume=args.resume)

if __name__=='__main__':main()

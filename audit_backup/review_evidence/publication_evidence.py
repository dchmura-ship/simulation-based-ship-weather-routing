from pathlib import Path
import json,csv,hashlib,sqlite3,collections,email.parser,re,ast
W=Path('work/publication');W.mkdir(exist_ok=True)
R=Path('outputs/SIMPAT_Reproducibility_Repository')
roots={k:Path(v) for k,v in json.loads(Path('work/build_state.json').read_text())['roots'].items()}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
counts={}
for exp,p,col in [('EXP1',roots['EXP1']/'pelny_20261116_210153_264873/results.csv','evaluations'),('EXP2',roots['EXP2']/'runs/full_20261117T142539658150Z/runs.csv','simulator_calls')]:
 rr=rows(p);counts[exp]={'runs':len(rr),'optimization_evaluations':sum(int(x[col]) for x in rr),'evidence':str(p.relative_to(roots[exp])),'sha256':sha(p)}
p=Path('C:/Users/dchmu/Desktop/exp3_controlspace_v3/runs/full/checkpoints.sqlite')
db=sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)
phases=[dict(zip(['phase','tasks','calls'],x)) for x in db.execute('select phase,count(*),sum(calls) from tasks group by phase')]
v=next(x for x in phases if x['phase']=='optimization');counts['EXP3']={'runs':v['tasks'],'optimization_evaluations':v['calls'],'evidence':'runs/full/checkpoints.sqlite (read-only original)','phases':phases};db.close()
parts=[]
for p in sorted(roots['SUPP'].glob('*/run_metadata.csv')):
 rr=rows(p);parts.append({'stage':p.parent.name,'runs':len(rr),'optimization_evaluations':sum(int(x['evaluations']) for x in rr),'sha256':sha(p)})
counts['EXP4']={'runs':sum(x['runs'] for x in parts),'optimization_evaluations':sum(x['optimization_evaluations'] for x in parts),'evidence':'original supplementary */run_metadata.csv','stages':parts}
counts['total']={k:sum(v[k] for v in counts.values()) for k in ['runs','optimization_evaluations']}
assert counts['total']=={'runs':34050,'optimization_evaluations':397468800}
(W/'counts.json').write_text(json.dumps(counts,indent=2),encoding='utf8')
sites=[Path('C:/Users/dchmu/Desktop/ICCS2027_NAPRAWIONE_SCIEZKI/iccs2027/.venv/Lib/site-packages'),Path('C:/Users/dchmu/Desktop/exp3_controlspace_v3/vendor')]
requirements={}
for p in R.glob('EXP*/requirements*.txt'):
 for line in p.read_text().splitlines():
  m=re.match(r'([A-Za-z0-9_-]+)([<>=!~].*)?',line)
  if m:requirements.setdefault(m[1].lower().replace('_','-'),[]).append({'file':p.relative_to(R).as_posix(),'requirement':line})
installed={}
for site in sites:
 for p in site.rglob('*.dist-info/METADATA'):
  msg=email.parser.Parser().parsestr(p.read_text(encoding='utf8'))
  name=msg.get('Name','').lower().replace('_','-')
  if not name:continue
  info={'name':msg['Name'],'version':msg['Version'],'license_expression':msg.get('License-Expression'),'license_field':msg.get('License','')[:500],'license_classifiers':[x for x in msg.get_all('Classifier',[]) if x.startswith('License')],'requires_dist':msg.get_all('Requires-Dist',[]),'metadata_sha256':sha(p),'license_files':[]}
  for f in p.parent.rglob('*'):
   if f.is_file() and any(x in f.name.lower() for x in ['license','copying','notice']):info['license_files'].append({'path':f.relative_to(p.parent).as_posix(),'sha256':sha(f),'text_excerpt':f.read_text(encoding='utf8',errors='replace')[:400]})
  installed.setdefault(name,[]).append(info)
queue=list(requirements);closure=set(queue)
while queue:
 name=queue.pop()
 for item in installed.get(name,[]):
  for req in item['requires_dist']:
   if 'extra ==' in req or 'extra==' in req:continue
   m=re.match(r'([\w.-]+)',req)
   if m:
    n=m[1].lower().replace('_','-')
    if n not in closure:closure.add(n);queue.append(n)
deps={'scope':'Declared requirements and available installed metadata; optional extras excluded; environment markers retained, not resolved for every platform. Not a complete historical binary SBOM.','declared':requirements,'packages':{n:installed.get(n,[]) for n in sorted(closure)}}
(W/'dependencies.json').write_text(json.dumps(deps,indent=2),encoding='utf8')
print('COUNTS',counts['total']);print('DEPENDENCIES',len(closure),'missing',[n for n in closure if not installed.get(n)])
for n in sorted(closure):
 print(n,[(i['version'],i['license_expression'] or i['license_classifiers'] or i['license_field'][:80]) for i in installed.get(n,[])])

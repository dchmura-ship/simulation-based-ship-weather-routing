"""Bounded check of all schema assertions reached by this CFF instance.

Not a general JSON Schema implementation. Unknown reached keywords fail closed.
Uses the official, unmodified CFF 1.2.0 schema and PyYAML for parsing.
"""
from pathlib import Path
import yaml,json,re,hashlib,urllib.parse
schema=json.loads(Path('work/publication/cff-schema-1.2.0.json').read_text())
path=Path('outputs/publication_review/simulation-based-ship-weather-routing/CITATION.cff')
instance=yaml.safe_load(path.read_text(encoding='utf8'))
annotations={'$id','$schema','$comment','title','description','examples','default','definitions'}
assertions={'$ref','type','required','properties','additionalProperties','anyOf','minLength','pattern','enum','items','minItems','uniqueItems','format'}
def check(value,rule):
 unknown=set(rule)-annotations-assertions
 if unknown:raise RuntimeError('Unsupported reached schema keywords: '+str(unknown))
 if '$ref' in rule:
  node=schema
  for key in rule['$ref'].removeprefix('#/').split('/'):node=node[key]
  return check(value,node)
 if 'anyOf' in rule and not any(check(value,x) for x in rule['anyOf']):return False
 if 'type' in rule and not isinstance(value,{'object':dict,'array':list,'string':str}[rule['type']]):return False
 if 'enum' in rule and value not in rule['enum']:return False
 if isinstance(value,dict):
  if set(rule.get('required',[]))-set(value):return False
  props=rule.get('properties',{})
  if rule.get('additionalProperties') is False and set(value)-set(props):return False
  if any(not check(v,props[k]) for k,v in value.items() if k in props):return False
 if isinstance(value,list):
  if len(value)<rule.get('minItems',0):return False
  if rule.get('uniqueItems') and len({json.dumps(x,sort_keys=True) for x in value})!=len(value):return False
  if 'items' in rule and any(not check(v,rule['items']) for v in value):return False
 if isinstance(value,str):
  if len(value)<rule.get('minLength',0):return False
  if 'pattern' in rule and not re.search(rule['pattern'],value):return False
  if rule.get('format')=='uri':
   u=urllib.parse.urlsplit(value)
   if not u.scheme or not u.netloc or any(c.isspace() for c in value):return False
 return True
assert check(instance,schema)
assert len(instance['authors'])==2 and 'license' not in instance and 'doi' not in instance and 'date-released' not in instance
result={'passed':True,'parser':'PyYAML '+yaml.__version__,'schema':'CFF 1.2.0 official tagged schema','schema_sha256':hashlib.sha256(Path('work/publication/cff-schema-1.2.0.json').read_bytes()).hexdigest(),'method':'Bounded local evaluator of every schema constraint reached by this file; not cffconvert. Unknown reached keywords fail closed.','software_authorship_confirmed':False}
Path('work/publication/cff_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

import json, pathlib, subprocess
root=pathlib.Path('gen'); lock=json.loads((root/'package-lock.json').read_text()); entries=lock['packages']; ws={}; deps={}; todo=['@genoffice/pdf2docx']
while todo:
 name=todo.pop(); entry=entries['node_modules/'+name]; path=entry.get('resolved','')
 if name.startswith('@genoffice/'):
  if name in ws: continue
  ws[name]=path; todo+=list(entries[path].get('dependencies',{}))
 else: deps[name]=entry['version']
print(ws,deps,flush=True)
subprocess.run(['tar','xzf','gen.tar.gz','-C','gen','--strip-components=1','--wildcards',*[f'*/{p}/src' for p in ws.values()]],check=True)
for path in (root/'packages').glob('*/package.json'):
 if str(path.parent.relative_to(root)) not in ws.values(): path.unlink()
 else:
  item=json.loads(path.read_text()); item.pop('devDependencies',None); path.write_text(json.dumps(item))
(root/'package.json').write_text(json.dumps(dict(name='pdfmini-headless-benchmark',private=True,type='module',workspaces=list(ws.values()),dependencies={**deps,'tsx':entries['node_modules/tsx']['version']})))
(root/'package-lock.json').rename('upstream-package-lock.json')

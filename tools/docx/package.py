from pathlib import Path as P
import json,zipfile,hashlib,shutil
out=P('out'); licenses=out/'licenses';licenses.mkdir(exist_ok=True)
with zipfile.ZipFile('node.zip') as z:
    node=z.read('node-v24.18.0-win-x64/node.exe')
    (licenses/'node.txt').write_bytes(z.read('node-v24.18.0-win-x64/LICENSE'))
local=P('/mnt/c/Program Files/nodejs/node.exe')
if local.is_file() and local.read_bytes()==node: shutil.copyfile(local,out/'node.exe')
else: (out/'node.exe').write_bytes(node)
(out/'node.exe').chmod(0o755)
for x in [P('gen/NOTICE'),*P('gen').glob('LICENSE*')]:shutil.copyfile(x,licenses/('GenOffice-'+x.name))
records=[]
for key in sorted(json.loads(P('meta.json').read_text())['inputs']):
    if not key.startswith('node_modules/'):continue
    pkg=P('gen',key).parent
    while not (pkg/'package.json').is_file():pkg=pkg.parent
    info=json.loads((pkg/'package.json').read_text()); name=info['name']; tag=name+'@'+info['version']
    if tag in records:continue
    records.append(tag)
    files=[f for f in pkg.iterdir() if f.name.lower().startswith(('licen','notice','copying'))]
    if name=='isarray':files.append(pkg/'README.md')
    if name=='@nodable/entities':files.append(P('entities.license'))
    if not files:raise ValueError(name)
    for f in files:shutil.copyfile(f,licenses/(tag.replace('/','-')+'-'+f.name))
(out/'NOTICE.txt').write_text('PdfMini DOCX worker 1.3.0\nNode.js v24.18.0 win-x64; see licenses/node.txt\nGenOffice bf8a650e9d46bd5562eb4cf93fc1e3df5ff81751 Apache-2.0; modified by PdfMini: footer, columns, table, short-footer, grid patches; bundled via esbuild. See licenses/ for upstream notices, PDFium and npm licenses.\n'+'\n'.join(records)+'\n')

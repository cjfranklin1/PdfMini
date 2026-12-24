"""Run with python3 tools/verify-word.py <test-word.ps1 output directory>."""
import os, sys, zipfile, unicodedata as u, xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path as P
if not __debug__: raise RuntimeError('Assertions required')
os.chdir(sys.argv[1])
logs=[P(name).read_text(encoding='utf-8-sig') for name in ['test.log','testmissing.log']]
assert all('ALL PASS' in log for log in logs)
assert '第 3 页以图片保留' in logs[0] and '组件缺失' in logs[1]
os.chdir('cases')
assert not list(P('.').glob('.pdfmini-*'))
assert len(list(P('.').glob('*.docx')))==5
for name in ['existing','race']: assert P(name+'.docx').read_bytes()==b'keep'
def xml(p):
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  return ET.fromstring(z.read('word/document.xml'))
def text(e):return u.normalize('NFKC',''.join(x.text or '' for x in e.findall('.//{*}t')))
c=xml('中文 输出 test.docx');assert all(s in text(c) for s in ['设备采购合同','PM-2026-042','12,840.50'])
m=xml('mixed.docx');assert '设备采购合同' in text(m) and m.findall('.//{*}drawing')
tables=xml('21 flow.docx').findall('.//{*}tbl');assert len(tables)==3
rows=[]
for t in tables:
 a=[[text(c) for c in row.findall('{*}tc')] for row in t.findall('{*}tr')];assert a[0]=='序号 物料 数量 单价 金额 备注'.split();rows+=a[1:22]
assert [a[0] for a in rows]==[f'{i:03}' for i in range(1,64)]
assert sum(Decimal(a[4]) for a in rows)==Decimal('5704.65')
print('PASS contract text, mixed drawing, headers',len(tables),'rows',len(rows),'sum 5704.65')
print('Windows assertions',sum(line.startswith('PASS ') for s in logs for line in s.splitlines()))

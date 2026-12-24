// PdfMini 1.3.0 offline worker. stdout is one UTF-8 JSON object.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {randomUUID} from 'node:crypto';
import {init} from '@embedpdf/pdfium';
import {convertPdfToDocx} from '@genoffice/pdf2docx';
import JSZip from 'jszip';

const [input,output]=process.argv.slice(2);
const result={version:'1.3.0',platform:process.platform,arch:process.arch,pid:process.pid};
function fail(code,error){throw Object.assign(new Error(error),{exit:code})}
async function run(){
  os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL);
  if(process.argv.length!==4 || ![input,output].every(p=>path.isAbsolute(p)&&
      (process.platform!=='win32'||/^[a-z]:[\\/][^:]*$/i.test(p))) ||
      !/\.pdf$/i.test(input)||!/\.docx$/i.test(output)) fail(2,'arguments');
  if(fs.existsSync(output)) fail(3,'exists');
  let data;
  try {data=fs.readFileSync(input)} catch {fail(4,'input')}
  if(!data.subarray(0,1024).includes('%PDF-')) fail(4,'invalid PDF');
  const buf=fs.readFileSync(new URL('./pdfium.wasm',import.meta.url));
  const w=await init({wasmBinary:buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength),thisProgram:process.execPath});
  const pdfium=w.pdfium??w;
  pdfium._PDFiumExt_Init();
  let doc;
  try { doc=await convertPdfToDocx(new Uint8Array(data),{pdfium}) }
  finally {pdfium._FPDF_DestroyLibrary()}
  const {pages,pageResults,warnings,docx}=doc;
  const imagePages=pageResults.filter(p=>['scanned','degraded'].includes(p.status)).map(p=>p.page);
  Object.assign(result,{pages,imagePages,warnings,status:pageResults.map(p=>p.status)});
  if(warnings.some(x=>x.includes('content dropped'))) fail(6,'page lost');
  if(!pages||imagePages.length===pages) fail(5,'no editable content');
  const zip=await JSZip.loadAsync(docx,{checkCRC32:true});
  const xml=await zip.file('word/document.xml').async('string');
  if(!/<w:t(?:\s[^>]*)?>[^<]*[^\s<][^<]*<\/w:t>/.test(xml)) fail(5,'no editable text');
  // Same-volume hard link is atomic and never replaces an existing file.
  const tmp=path.join(path.dirname(output),`.pdfmini-${randomUUID()}.tmp`);
  let owned=false;
  try {
    const fd=fs.openSync(tmp,'wx'); owned=true;
    try {fs.writeFileSync(fd,docx);fs.fsyncSync(fd)} finally {fs.closeSync(fd)}
    fs.linkSync(tmp,output);
  } catch(e){fail(e.code==='EEXIST'?3:7,e.code||'write')}
  finally {if(owned)try{fs.unlinkSync(tmp)}catch{warnings.push('temporary file cleanup failed')}}
}
try {await run();result.code=0}
catch(e){result.code=e.exit||6;result.error=String(e.message).slice(0,300)}
process.exitCode=result.code;
process.stdout.write(JSON.stringify(result)+'\n');

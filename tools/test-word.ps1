param([Parameter(Mandatory=$true)][string]$Dist,[Parameter(Mandatory=$true)][string]$Fixtures,[Parameter(Mandatory=$true)][string]$Out)
$ErrorActionPreference='Stop'
$Dist=(Resolve-Path -LiteralPath $Dist).Path
$Fixtures=(Resolve-Path -LiteralPath $Fixtures).Path
$Out=(New-Item -ItemType Directory -Path $Out).FullName
$full=New-Item -ItemType Directory -Path "$Out\full app"
$missing=New-Item -ItemType Directory -Path "$Out\missing"
foreach ($path in @($full.FullName,$missing.FullName)) {
 Copy-Item -LiteralPath "$Dist\PdfMini.exe","$Dist\pdfium.dll" -Destination $path
}
Copy-Item -LiteralPath "$Dist\docx" -Destination $full.FullName -Recurse
$inputDir=New-Item -ItemType Directory -Path "$Out\cases"
Copy-Item -Path "$Fixtures\*.pdf" -Destination $inputDir.FullName
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 /codepage:65001 /r:System.Windows.Forms.dll /r:System.Drawing.dll "/out:$full\WordTest.exe" "$PSScriptRoot\..\test\WordTest.cs"
if($LASTEXITCODE -ne 0){ throw 'test compile failed' }
Copy-Item -LiteralPath "$full\WordTest.exe" -Destination $missing.FullName
function TestApp($folder,$mode){
 $si=New-Object Diagnostics.ProcessStartInfo
 $si.FileName="$folder\WordTest.exe"; $si.WorkingDirectory=$Out
 $si.Arguments='"'+$inputDir.FullName+'" '+$mode
 $si.UseShellExecute=$false; $si.CreateNoWindow=$true
 $si.EnvironmentVariables['NODE_OPTIONS']='--invalid-test-option';$si.EnvironmentVariables['NODE_PATH']='Z:\not-used';$si.EnvironmentVariables['PATH']=''
 $si.RedirectStandardOutput=$true;$si.RedirectStandardError=$true
 $si.StandardOutputEncoding=[Text.Encoding]::UTF8
 $p=[Diagnostics.Process]::Start($si)
 try {
  $p.ProcessorAffinity=1; $p.PriorityClass='BelowNormal'
  $a=$p.StandardOutput.ReadToEndAsync();$b=$p.StandardError.ReadToEndAsync()
  if(!$p.WaitForExit(120000)){ $p.Kill();$p.WaitForExit();throw 'test timeout' }
  $log=$a.Result+$b.Result
  [IO.File]::WriteAllText("$Out\test$mode.log",$log)
  $log
  if($p.ExitCode -ne 0 -or !$log.Contains('ALL PASS')){throw "failed: $folder"}
 } finally {$p.Dispose()}
}
TestApp $full.FullName ''
TestApp $missing.FullName 'missing'
if(Get-Process node,WordTest -ErrorAction SilentlyContinue | Where-Object {$_.Path -like "$Out\*"}) {throw 'residual process'}
'PASS no residual process'

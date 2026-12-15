param(
 [Parameter(Mandatory=$true)][string]$Scratch,
 [Parameter(Mandatory=$true)][string]$Tools,
 [string]$Python='python'
)
$ErrorActionPreference='Stop'
$p=$Python
$book=Join-Path $Scratch 'format.xlsx'
$roles=@('--print-output','Summary','--print-support','Specimen Review','--print-support','Locality Registry','--print-support','Research Sources','--print-support','Evidence Associations','--print-support','Uncertainty Analysis','--print-support','Unresolved and Priority Review','--print-input','Original Data','--print-support','Methodology and Data Dictionary')
& $p -c "import os,sys,runpy;os.fchmod=getattr(os,'fchmod',lambda *args:None);sys.argv=sys.argv[1:];sys.path.insert(0,os.path.dirname(sys.argv[0]));runpy.run_path(sys.argv[0],run_name='__main__')" "$tools\set_default_font.py" $book --middle @roles
if ($LASTEXITCODE -ne 0) { throw 'Spreadsheet formatting or verification failed' }
& $p "$tools\check_style.py" $book --middle @roles --title 'Summary!B2:I2' --gutter 'Summary!A'
if ($LASTEXITCODE -ne 0) { throw 'Spreadsheet formatting or verification failed' }
& $p "$tools\check_formulas.py" $book
if ($LASTEXITCODE -ne 0) { throw 'Spreadsheet formula checks failed' }

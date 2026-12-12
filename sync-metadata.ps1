$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw 'Git pull failed' }
python sync_metadata.py
$result = $LASTEXITCODE
git add -- wiki-metadata.json
if ($LASTEXITCODE -ne 0) { throw 'Git add failed' }
git diff --cached --quiet -- wiki-metadata.json
if ($LASTEXITCODE -eq 1) {
    git commit -m "Fill missing Wiki ranking metadata" -- wiki-metadata.json
    if ($LASTEXITCODE -ne 0) { throw 'Git commit failed' }
    git pull --rebase origin main
    if ($LASTEXITCODE -ne 0) { throw 'Git rebase failed' }
    git push origin HEAD:main
    if ($LASTEXITCODE -ne 0) { throw 'Git push failed' }
}
if ($result -ne 0) { throw 'Some metadata could not be retrieved; successful updates were preserved.' }

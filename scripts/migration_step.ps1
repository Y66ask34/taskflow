$ErrorActionPreference = 'Stop'
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$branch = $env:TASKFLOW_BRANCH
if ($branch -eq '<default>') { $branch = 'dev' }
if ($branch -ne '__BRANCH__') { Write-Host "Schema migration skipped for $branch"; exit 0 }
$number = $env:TASKFLOW_BUILD_NUMBER
if ($number -notmatch '^[0-9]+$') { throw 'Invalid build number' }
$referenceHost = '__REFERENCE_USER__@__REFERENCE_IP__'
$referenceKey = 'C:/Users/1/.ssh/__REFERENCE_KEY__'
$targetHost = '__TARGET_USER__@__TARGET_IP__'
$targetKey = 'C:/Users/1/.ssh/__TARGET_KEY__'
function Read-Schema($hostAddress, $keyFile, $container) {
    $result = Get-Content -Raw -Encoding UTF8 scripts/schema_snapshot.py | ssh -i $keyFile -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 $hostAddress "docker exec -i $container python -"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot read application schema' }
    return (($result -join "`n") | ConvertFrom-Json | ConvertTo-Json -Depth 30 -Compress)
}
function Schema-Hash($value) {
    $hash = [Security.Cryptography.SHA256]::Create()
    return ([BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($value)))).Replace('-','').ToLowerInvariant()
}
$reference = Read-Schema $referenceHost $referenceKey '__REFERENCE_APP__'
$before = Read-Schema $targetHost $targetKey '__TARGET_APP__'
$expected = Get-Content -Raw -Encoding UTF8 db/schema/003.json | ConvertFrom-Json | ConvertTo-Json -Depth 30 -Compress
if ($reference -ne $expected) { throw 'Reference schema is not the approved target revision003' }
Write-Host ('Reference schema SHA256: ' + (Schema-Hash $reference))
Write-Host ('Target before SHA256: ' + (Schema-Hash $before))
Write-Host ('Before migration schemas equal: ' + ($reference -eq $before))
$bundle = "taskflow-bundles/ci-$number"
$archive = Join-Path $env:TEMP ("taskflow-db-ci-$number.tar.gz")
try {
    tar -czf $archive db scripts
    if ($LASTEXITCODE -ne 0) { throw 'Cannot package migrations' }
    ssh -i $targetKey -o BatchMode=yes -o StrictHostKeyChecking=yes $targetHost "mkdir -p ~/$bundle"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot prepare migration directory' }
    scp -i $targetKey -o BatchMode=yes -o StrictHostKeyChecking=yes $archive "${targetHost}:taskflow-bundles/ci-$number.tar.gz"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot transfer migrations' }
    ssh -i $targetKey -o BatchMode=yes -o StrictHostKeyChecking=yes $targetHost "tar -xzf ~/taskflow-bundles/ci-$number.tar.gz -C ~/$bundle && chmod -R a+rX ~/$bundle && bash ~/$bundle/scripts/migrate.sh __TARGET__ ~/$bundle 003"
    if ($LASTEXITCODE -ne 0) { throw 'Backup or Liquibase migration failed' }
} finally {
    Remove-Item -LiteralPath $archive -Force -ErrorAction SilentlyContinue
}
$after = Read-Schema $targetHost $targetKey '__TARGET_APP__'
if ($reference -ne $after) { throw 'Application schemas still differ after migration' }
Write-Host ('Target after SHA256: ' + (Schema-Hash $after))
Write-Host '__REFERENCE_LABEL__/__TARGET_LABEL__ application schemas are identical after migration'

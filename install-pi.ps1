param([string]$PiHost = 'dustpi.local')
$ErrorActionPreference = 'Stop'
$destination = "dust@$PiHost"
$bundle = Join-Path ([System.IO.Path]::GetTempPath()) ("dustplume-" + [guid]::NewGuid() + ".tar.gz")
$files = @(
    'collect_training_years.py', 'dustplume.service',
    'dashboard/server.py', 'dashboard/index.html', 'dashboard/app.js', 'dashboard/style.css',
    'prototype/cnn_runtime.py', 'prototype/cloud_aware.py', 'prototype/dust_model.py',
    'prototype/cnn_comparison/cnn.npz'
)
$name = Split-Path -Leaf $bundle
try {
    tar -czf $bundle -C $PSScriptRoot @files
    if ($LASTEXITCODE) { throw "Could not package DustPlume." }
    scp -o ConnectTimeout=10 $bundle "${destination}:$name"
    if ($LASTEXITCODE) { throw "Copy to the Pi failed." }
    ssh -t $destination "mkdir -p DustPlume-live .config/systemd/user && tar -xzf $name -C DustPlume-live && rm -f $name && cp DustPlume-live/dustplume.service .config/systemd/user/ && systemctl --user daemon-reload && sudo loginctl enable-linger dust && systemctl --user enable dustplume.service && systemctl --user restart dustplume.service && systemctl --user is-active dustplume.service"
    if ($LASTEXITCODE) { throw "Pi service setup failed. See the message above." }
    Write-Host "Open http://${PiHost}:8766 after the first image is published."
} finally {
    if (Test-Path -LiteralPath $bundle) { Remove-Item -LiteralPath $bundle }
}

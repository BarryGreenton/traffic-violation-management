param(
    [Parameter(Mandatory=$true)][string]$SdkRoot,
    [string]$JdkRoot = $env:JAVA_HOME
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'android-demo'
$out = Join-Path $root 'data/build/android'
$classes = Join-Path $out 'classes'
$tools = Join-Path $SdkRoot 'build-tools/35.0.0'
$platform = Join-Path $SdkRoot 'platforms/android-35/android.jar'
if (!$JdkRoot -or !(Test-Path -LiteralPath $platform) -or !(Test-Path -LiteralPath $tools)) {
    throw '需要 JDK、Android SDK platform 35 和 build-tools 35.0.0。'
}
New-Item -ItemType Directory -Path $classes -Force | Out-Null
$env:JAVA_HOME = $JdkRoot
$env:Path = (Join-Path $JdkRoot 'bin') + [IO.Path]::PathSeparator + $env:Path

function Invoke-Checked([string]$program, [string[]]$arguments) {
    & $program @arguments
    if ($LASTEXITCODE) { throw "Android 构建步骤失败 $program ($LASTEXITCODE)" }
}

$files = @(Get-ChildItem -LiteralPath (Join-Path $source 'src') -Filter '*.java' -Recurse | Select-Object -ExpandProperty FullName)
$manifest = Join-Path $source 'AndroidManifest.xml'
$javaJar = Join-Path $out 'classes.jar'
$baseApk = Join-Path $out 'unsigned.apk'
$alignApk = Join-Path $out 'aligned.apk'
$apk = Join-Path $out 'TrafficDemo.apk'
$keystore = Join-Path $out 'demo-keystore.jks'
Invoke-Checked (Join-Path $JdkRoot 'bin/javac.exe') (@('-encoding','UTF-8','--release','8','-classpath',$platform,'-d',$classes) + $files)
Invoke-Checked (Join-Path $JdkRoot 'bin/jar.exe') @('cf',$javaJar,'-C',$classes,'.')
Invoke-Checked (Join-Path $tools 'd8.bat') @('--release','--min-api','23','--lib',$platform,'--output',$out,$javaJar)
Invoke-Checked (Join-Path $tools 'aapt2.exe') @('link','--manifest',$manifest,'-I',$platform,'--min-sdk-version','23','--target-sdk-version','34','--version-code','1','--version-name','0.1.0','-o',$baseApk)
Invoke-Checked (Join-Path $JdkRoot 'bin/jar.exe') @('uf',$baseApk,'-C',$out,'classes.dex')
Invoke-Checked (Join-Path $tools 'zipalign.exe') @('-f','4',$baseApk,$alignApk)
if (!(Test-Path -LiteralPath $keystore)) {
    Invoke-Checked (Join-Path $JdkRoot 'bin/keytool.exe') @('-genkeypair','-keystore',$keystore,'-storepass','android','-keypass','android','-alias','trafficdemo','-keyalg','RSA','-keysize','2048','-validity','3650','-dname','CN=Traffic Course Demo')
}
Invoke-Checked (Join-Path $tools 'apksigner.bat') @('sign','--ks',$keystore,'--ks-pass','pass:android','--key-pass','pass:android','--out',$apk,$alignApk)
Invoke-Checked (Join-Path $tools 'apksigner.bat') @('verify','--verbose',$apk)
Get-Item -LiteralPath $apk | Select-Object FullName,Length

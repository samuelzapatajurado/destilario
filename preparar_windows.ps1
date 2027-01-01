# Comprueba las dos piezas de Microsoft que necesita Destilario y, si falta
# alguna, la descarga de Microsoft, comprueba su firma y la instala.
#   Visual C++ (x64): sin ella no cargan PyTorch ni onnxruntime.
#   WebView2: dibuja la ventana. Windows 11 la trae; Windows 10 puede no tenerla.
# Con -SoloRevisar no instala nada. Sale con 1 si falta algo.
param([switch]$SoloRevisar)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # con la barra, la descarga es mucho más lenta
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

# Microsoft pide una versión igual o más nueva que aquella con la que se compiló
# el programa: onnxruntime viene compilado con la 14.44.
$vcMinima = [version]'14.44'

function Get-VisualC {
    $menor = $null
    foreach ($dll in 'msvcp140.dll', 'msvcp140_1.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') {
        $ruta = Join-Path ([Environment]::SystemDirectory) $dll
        if (-not (Test-Path $ruta)) { return $null }
        $v = (Get-Item $ruta).VersionInfo
        $v = [version]::new($v.FileMajorPart, $v.FileMinorPart)
        if (-not $menor -or $v -lt $menor) { $menor = $v }
    }
    return $menor
}

function Get-WebView2 {
    $clave = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($raiz in 'HKLM:\SOFTWARE\WOW6432Node', 'HKLM:\SOFTWARE', 'HKCU:\Software') {
        $pv = (Get-ItemProperty (Join-Path $raiz $clave) -ErrorAction SilentlyContinue).pv
        if ($pv -and $pv -ne '0.0.0.0') { return $pv }
    }
    return $null
}

function Install-DeMicrosoft($nombre, $url, $argumentos, [switch]$Administrador) {
    $carpeta = Join-Path $env:TEMP ('destilario_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $carpeta | Out-Null
    try {
        $exe = Join-Path $carpeta 'instalador.exe'
        Write-Host "      Descargando $nombre de Microsoft..."
        Invoke-WebRequest -Uri $url -OutFile $exe -UseBasicParsing
        $firma = Get-AuthenticodeSignature $exe
        if ($firma.Status -ne 'Valid' -or $firma.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
            throw 'el archivo descargado no trae la firma de Microsoft, así que no se abrió.'
        }
        $opciones = @{ FilePath = $exe; ArgumentList = $argumentos; PassThru = $true }
        if ($Administrador) {
            Write-Host '      Windows te pedirá permiso de administrador: pulsa Sí.'
            $opciones.Verb = 'RunAs'
        }
        # El código de salida no decide: quien llama vuelve a comprobar la pieza.
        # Sin -Wait, que también esperaría al actualizador de Edge que queda abierto.
        $proceso = Start-Process @opciones
        $null = $proceso.Handle   # sin esto, ExitCode llega vacío
        $proceso.WaitForExit()
        $codigo = $proceso.ExitCode
        Write-Host "      Instalador de $nombre terminado (código $codigo)."
        if ($codigo -eq 3010) { Write-Host '      Windows pide reiniciar cuando puedas.' -ForegroundColor Yellow }
    } catch {
        Write-Host "      No se pudo instalar ${nombre}: $($_.Exception.Message)" -ForegroundColor Yellow
    } finally {
        Remove-Item $carpeta -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$falta = $false

$vc = Get-VisualC
if (-not $SoloRevisar -and (-not $vc -or $vc -lt $vcMinima)) {
    Install-DeMicrosoft 'Visual C++' 'https://aka.ms/vc14/vc_redist.x64.exe' '/install /passive /norestart' -Administrador
    $vc = Get-VisualC
}
if ($vc -and $vc -ge $vcMinima) {
    Write-Host "      Visual C++ $vc : bien"
} else {
    $falta = $true
    $hay = if ($vc) { "hay la $vc, antigua" } else { 'no está' }
    Write-Host "      FALTA Visual C++ x64, versión $vcMinima o posterior ($hay)." -ForegroundColor Yellow
    Write-Host '      Instálalo a mano desde https://aka.ms/vc14/vc_redist.x64.exe'
}

$wv = Get-WebView2
if (-not $SoloRevisar -and -not $wv) {
    Install-DeMicrosoft 'WebView2' 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' '/silent /install'
    $wv = Get-WebView2
}
if ($wv) {
    Write-Host "      WebView2 $wv : bien"
} else {
    $falta = $true
    Write-Host '      FALTA WebView2, que dibuja la ventana.' -ForegroundColor Yellow
    Write-Host '      Instálalo a mano desde https://go.microsoft.com/fwlink/p/?LinkId=2124703'
}

if ($falta) { exit 1 }
exit 0

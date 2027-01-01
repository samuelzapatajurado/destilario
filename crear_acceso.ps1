# Crea el acceso directo de Destilario en el Escritorio y en el Menú Inicio,
# con icono propio, sin consola negra y con AppUserModelID único.
# También repunta accesos anclados (barra de tareas / Inicio) y limpia los
# accesos obsoletos de MinerU.
param([switch]$Callado)
$ErrorActionPreference = 'Stop'

$appdir = Split-Path -Parent $MyInvocation.MyCommand.Path
$idApp  = 'SamuelZapataJurado.Destilario'

# ----------------------------------------------------------------------
#  1. Localizar el entorno del motor y el pythonw.exe de su Python base
# ----------------------------------------------------------------------
$entorno = $null

# Los dos archivos están en UTF-8; sin decirlo, PowerShell 5.1 daña las tildes
# de la ruta (un usuario "José", por ejemplo) y no encuentra el motor.
$motor = Join-Path $appdir 'motor.txt'
if (Test-Path $motor) {
    $py = (Get-Content $motor -Raw -Encoding UTF8).Trim()
    if ($py -and (Test-Path $py)) { $entorno = Split-Path (Split-Path $py) }
}

if (-not $entorno) {
    foreach ($cand in @('C:\Herramientas\mineru4\.venv')) {
        if (-not $entorno -and (Test-Path $cand)) { $entorno = $cand }
    }
}

$pw = $null
if ($entorno) {
    $cfg = Join-Path $entorno 'pyvenv.cfg'
    if (Test-Path $cfg) {
        $base = ((Get-Content $cfg -Encoding UTF8 | Where-Object { $_ -match '^\s*home\s*=' }) -replace '^\s*home\s*=\s*', '').Trim()
        $cand = Join-Path $base 'pythonw.exe'
        if ($base -and (Test-Path $cand)) { $pw = $cand }
    }
    if (-not $pw) {
        $cand = Join-Path $entorno 'Scripts\pythonw.exe'
        if (Test-Path $cand) { $pw = $cand }
    }
}

if (-not $pw) {
    Write-Host ""
    Write-Host "No se encontro el entorno del motor." -ForegroundColor Yellow
    Write-Host "Ejecuta primero instalar.bat y vuelve a intentarlo." -ForegroundColor Yellow
    if (-not $Callado) { Read-Host "Enter para salir" | Out-Null }
    exit 1
}

# ----------------------------------------------------------------------
#  2. Copiar el icono a una carpeta local fija fuera de la nube
# ----------------------------------------------------------------------
$localDir = Join-Path $env:LOCALAPPDATA 'Destilario'
if (-not (Test-Path $localDir)) { New-Item -ItemType Directory -Path $localDir | Out-Null }

$iconOrigen = Join-Path $appdir 'destilario.ico'
$iconLocal  = Join-Path $localDir 'destilario-1.ico'
if (Test-Path $iconOrigen) {
    Copy-Item $iconOrigen $iconLocal -Force
}

# ----------------------------------------------------------------------
#  3. Accesos directos con AppUserModelID vía COM
# ----------------------------------------------------------------------
if (-not ('AccesoDestilario' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

public static class AccesoDestilario {
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class CShellLink {}

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int c, IntPtr fd, uint fl);
        void GetIDList(out IntPtr p);
        void SetIDList(IntPtr p);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetHotkey(out short h);
        void SetHotkey(short h);
        void GetShowCmd(out int s);
        void SetShowCmd(int s);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c, out int i);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r);
        void Resolve(IntPtr h, uint f);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PROPERTYKEY { public Guid fmtid; public uint pid; }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    interface IPropertyStore {
        void GetCount(out uint c);
        void GetAt(uint i, out PROPERTYKEY k);
        void GetValue(ref PROPERTYKEY k, out PROPVARIANT v);
        void SetValue(ref PROPERTYKEY k, ref PROPVARIANT v);
        void Commit();
    }

    public static void Crear(string lnk, string destino, string args, string carpeta,
                             string icono, string descripcion, string appId) {
        var link = (IShellLinkW)new CShellLink();
        link.SetPath(destino);
        link.SetArguments(args);
        link.SetWorkingDirectory(carpeta);
        if (icono != null) link.SetIconLocation(icono, 0);
        link.SetDescription(descripcion);
        link.SetShowCmd(1);
        var store = (IPropertyStore)link;
        // PKEY_AppUserModel_ID
        var clave = new PROPERTYKEY { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid = 5 };
        var valor = new PROPVARIANT { vt = 31, p = Marshal.StringToCoTaskMemUni(appId) };
        try {
            store.SetValue(ref clave, ref valor);
            store.Commit();
        } finally {
            Marshal.FreeCoTaskMem(valor.p);
        }
        ((IPersistFile)link).Save(lnk, true);
    }
}
'@
}

$args_   = '"' + (Join-Path $appdir 'Destilario.pyw') + '"'
$desc    = 'Destilario: destila documentos en conocimiento citable'
$icono   = if (Test-Path $iconLocal) { $iconLocal } else { $null }
$desktop = [Environment]::GetFolderPath('Desktop')
$inicio  = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'

foreach ($carpeta in @($desktop, $inicio)) {
    [AccesoDestilario]::Crear((Join-Path $carpeta 'Destilario.lnk'), $pw, $args_, $appdir, $icono, $desc, $idApp)
    # Limpiar accesos antiguos con el nombre viejo
    foreach ($viejo in @('MinerU.lnk', 'MinerU.bat', 'MinerU_App.lnk')) {
        $ruta = Join-Path $carpeta $viejo
        if (Test-Path $ruta) { Remove-Item $ruta -Force }
    }
}

# ----------------------------------------------------------------------
#  4. Repuntar accesos anclados (barra de tareas y menú Inicio) IN-PLACE.
#     IMPORTANTE: nunca borrar ni renombrar el archivo .lnk dentro de
#     User Pinned\TaskBar, porque Windows 11 lo desancla automáticamente.
# ----------------------------------------------------------------------
$anclados   = Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned'
$repuntados = 0
if (Test-Path $anclados) {
    $ws = New-Object -ComObject WScript.Shell
    foreach ($f in Get-ChildItem $anclados -Recurse -Filter *.lnk) {
        $a = $ws.CreateShortcut($f.FullName)
        if ($a.Arguments -notlike '*MinerU_App.pyw*' -and $a.Arguments -notlike '*Destilario.pyw*') { continue }
        [AccesoDestilario]::Crear($f.FullName, $pw, $args_, $appdir, $icono, $desc, $idApp)
        $repuntados++
    }
}

try { ie4uinit.exe -show } catch {}

Write-Host ""
Write-Host "Listo. Destilario en el escritorio y en el menu Inicio, con icono propio y sin consola." -ForegroundColor Green
if ($repuntados) {
    Write-Host "Actualizados $repuntados icono(s) anclado(s)." -ForegroundColor Green
}
Write-Host "Abre con: $pw" -ForegroundColor DarkGray
if (-not $Callado) { Start-Sleep -Seconds 2 }

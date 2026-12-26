# Finish the desktop app's .exe: give it its icon, and mark it as a program with a window, so that
# Windows opens no console with it.
#   powershell -File tools/windows_app.ps1 PROGRAM.exe ICON.ico
param([Parameter(Mandatory)][string]$Program, [Parameter(Mandatory)][string]$Icon)
$ErrorActionPreference = 'Stop'
$Program = (Resolve-Path $Program).Path
$Icon = (Resolve-Path $Icon).Path

Add-Type -Namespace Native -Name Resource -MemberDefinition @'
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern IntPtr BeginUpdateResourceW(string file, bool deleteExisting);
[DllImport("kernel32.dll", SetLastError = true)]
public static extern bool UpdateResourceW(IntPtr update, IntPtr type, IntPtr name, ushort language, byte[] data, uint size);
[DllImport("kernel32.dll", SetLastError = true)]
public static extern bool EndUpdateResourceW(IntPtr update, bool discard);
'@
function Check($ok, $what) {
    if (-not $ok) { throw "${what}: error $([Runtime.InteropServices.Marshal]::GetLastWin32Error())" }
}

# An .ico is a table of images. In a program each image is a resource of its own (type 3), and the
# table (type 14) has their numbers in place of their offsets.
$ico = [IO.File]::ReadAllBytes($Icon)
$count = [BitConverter]::ToUInt16($ico, 4)
$group = New-Object IO.MemoryStream
$group.Write($ico, 0, 6)
$update = [Native.Resource]::BeginUpdateResourceW($Program, $false)
Check ($update -ne [IntPtr]::Zero) 'BeginUpdateResource'
for ($i = 0; $i -lt $count; $i++) {
    $entry = 6 + 16 * $i
    $size = [BitConverter]::ToUInt32($ico, $entry + 8)
    $at = [BitConverter]::ToUInt32($ico, $entry + 12)
    $image = New-Object byte[] $size
    [Array]::Copy($ico, $at, $image, 0, $size)
    Check ([Native.Resource]::UpdateResourceW($update, [IntPtr]3, [IntPtr]($i + 1), 0, $image, $size)) 'UpdateResource'
    $group.Write($ico, $entry, 12)
    $group.Write([BitConverter]::GetBytes([uint16]($i + 1)), 0, 2)
}
$table = $group.ToArray()
Check ([Native.Resource]::UpdateResourceW($update, [IntPtr]14, [IntPtr]1, 0, $table, $table.Length)) 'UpdateResource'
Check ([Native.Resource]::EndUpdateResourceW($update, $false)) 'EndUpdateResource'

# The subsystem is at 68 in the optional header, which follows the 24 bytes of the PE header.
$exe = [IO.File]::ReadAllBytes($Program)
$subsystem = [BitConverter]::ToInt32($exe, 0x3c) + 24 + 68
if ([BitConverter]::ToUInt16($exe, $subsystem) -notin 2, 3) { throw 'this is not a program with a known subsystem' }
$exe[$subsystem] = 2
[IO.File]::WriteAllBytes($Program, $exe)

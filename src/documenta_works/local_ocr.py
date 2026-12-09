"""Run the platform OCR engine on an in-memory image."""

import base64
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys


_WINDOWS_OCR = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$stream = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]::new()
$writer = [Windows.Storage.Streams.DataWriter, Windows.Storage.Streams, ContentType=WindowsRuntime]::new($stream)
$decoderType = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$bitmapType = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$resultType = [Windows.Media.Ocr.OcrResult, Windows.Media.Ocr, ContentType=WindowsRuntime]
$engine = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]::TryCreateFromUserProfileLanguages()
if (!$engine) { exit 2 }
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Wait-Result($operation, $type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult()
}
$stdin = [Console]::OpenStandardInput()
$bytes = [IO.MemoryStream]::new()
$stdin.CopyTo($bytes)
$writer.WriteBytes($bytes.ToArray())
$null = Wait-Result ($writer.StoreAsync()) ([UInt32])
$null = $writer.DetachStream()
$stream.Seek(0)
$decoder = Wait-Result ($decoderType::CreateAsync($stream)) $decoderType
$format = [Windows.Graphics.Imaging.BitmapPixelFormat, Windows.Graphics.Imaging, ContentType=WindowsRuntime]::Bgra8
$alpha = [Windows.Graphics.Imaging.BitmapAlphaMode, Windows.Graphics.Imaging, ContentType=WindowsRuntime]::Ignore
$bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync($format, $alpha)) $bitmapType
$result = Wait-Result ($engine.RecognizeAsync($bitmap)) $resultType
[Console]::Write(($result.Lines | ForEach-Object { $_.Text }) -join "`n")
"""


def recognize_pdf_image(image):
    if sys.platform == "win32":
        windows = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        powershell = windows / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        encoded = base64.b64encode(_WINDOWS_OCR.encode("utf-16-le")).decode("ascii")
        command = [str(powershell), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    else:
        tesseract = shutil.which("tesseract")
        if not tesseract:
            return ""
        command = [tesseract, "stdin", "stdout"]

    width, height = image.size
    if min(width, height) < 50 or width * height > 12_000_000:
        return ""
    image.thumbnail((2400, 2400))
    encoded_image = io.BytesIO()
    image.convert("RGBA").save(encoded_image, format="PNG")
    try:
        result = subprocess.run(
            command, input=encoded_image.getvalue(), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else ""

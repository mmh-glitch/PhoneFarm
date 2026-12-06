# اجرای شبیه‌ساز اندروید برای ضبط آموزش + نمایش/ضبط با scrcpy
$sdk = "$env:LOCALAPPDATA\Android\Sdk"
$scrcpy = "$env:LOCALAPPDATA\PhoneFarmPro\scrcpy-win64-v3.3.4"
Start-Process "$sdk\emulator\emulator.exe" -ArgumentList "-avd","Medium_Phone_API_36.1","-gpu","host","-no-snapshot-save"
& "$scrcpy\adb.exe" wait-for-device
Write-Host "گوشی بالا آمد. برای ضبط آموزش:"
Write-Host "  $scrcpy\scrcpy.exe --record=lesson1.mp4 --show-touches"

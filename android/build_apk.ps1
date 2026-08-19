# =========================================================
# android/build_apk.ps1 - 一键构建 AI辩论台 安卓 APK
# 用法: powershell -ExecutionPolicy Bypass -File android\build_apk.ps1
# =========================================================
$ErrorActionPreference = 'Stop'
$SDK = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { 'E:\Android\sdk' }
$BT = Join-Path $SDK 'build-tools\34.0.0'
$PLAT = Join-Path $SDK 'platforms\android-34'
$APP = Join-Path $PSScriptRoot '.'   # android 目录
$ROOT = Split-Path $PSScriptRoot -Parent   # 项目根
$KS = Join-Path $APP 'release.keystore'
$KS_PASS = 'aidebate123'
$OUT = Join-Path $ROOT 'AI辩论台_v2.7-1.apk'

# 同步移动版网页
Copy-Item (Join-Path $ROOT 'mobile\index.html') (Join-Path $APP 'assets\index.html') -Force
Write-Host '已同步 index.html 到 assets'

# 1) 资源
New-Item -ItemType Directory -Force -Path "$APP\build\out","$APP\build\gen" | Out-Null
& "$BT\aapt2.exe" compile --dir "$APP\res" -o "$APP\build\out\res.zip" | Out-Null
& "$BT\aapt2.exe" link -o "$APP\build\out\base.apk" --manifest "$APP\AndroidManifest.xml" -I "$PLAT\android.jar" --java "$APP\build\gen" --min-sdk-version 24 --target-sdk-version 34 "$APP\build\out\res.zip"
# 2) javac
New-Item -ItemType Directory -Force -Path "$APP\build\classes" | Out-Null
javac -encoding UTF-8 -source 1.8 -target 1.8 -bootclasspath "$PLAT\android.jar" -d "$APP\build\classes" "$APP\src\com\aidebate\app\MainActivity.java" "$APP\build\gen\com\aidebate\app\R.java"
# 3) d8
New-Item -ItemType Directory -Force -Path "$APP\build\out\dex" | Out-Null
& "$BT\d8.bat" --release --min-api 24 --lib "$PLAT\android.jar" --output "$APP\build\out\dex" "$APP\build\classes\com\aidebate\app\*.class"
# 4) 打包
$env:PYTHONIOENCODING = 'utf-8'
python -c "import zipfile,sys
app=sys.argv[1]
with zipfile.ZipFile(app+r'\build\out\base.apk','r') as zin:
    with zipfile.ZipFile(app+r'\build\out\unsigned.apk','w',zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            if it.filename=='assets/index.html': continue
            zout.writestr(it, zin.read(it.filename))
        with open(app+r'\build\out\dex\classes.dex','rb') as f: zout.writestr('classes.dex', f.read())
        with open(app+r'\assets\index.html','rb') as f: zout.writestr('assets/index.html', f.read())
print('打包完成')" $APP
# 5) zipalign
& "$BT\zipalign.exe" -f 4 "$APP\build\out\unsigned.apk" "$APP\build\out\aligned.apk"
# 6) 签名（用 ASCII 中间名，避免中文路径编码问题；--ks-pass 不加引号）
$signed = Join-Path $APP 'build\out\AIDebate-signed.apk'
& "$BT\apksigner.bat" sign --ks $KS --ks-pass pass:$KS_PASS --ks-key-alias aidebate --out $signed (Join-Path $APP 'build\out\aligned.apk')
if ($signed -and (Test-Path $signed)) { Copy-Item $signed $OUT -Force }
Write-Host "✅ APK 已生成: $OUT"

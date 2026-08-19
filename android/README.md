# AI辩论台 · 安卓 APK 构建说明

安卓 APK 是 `mobile/index.html` 的 WebView 封装（联网调用云端 OpenAI 兼容 API），
采用**免 Gradle** 的手动打包方式（用 Android SDK 的 `aapt2 / d8 / apksigner`）。

## 前提
- Android SDK（`build-tools`、`platforms/android-34`）
- JDK 8+（`javac`、`keytool`）
- Python（打包 zip）

## 结构
```
android/
├── AndroidManifest.xml        # 清单：INTERNET 权限、启动 Activity、图标
├── src/com/aidebate/app/MainActivity.java   # WebView 加载 assets/index.html
├── res/drawable/ic_launcher.png             # 应用图标
├── assets/index.html          # 从 mobile/index.html 复制
├── release.keystore           # 签名密钥（勿提交/外泄）
└── build/                     # 构建中间产物（gitignore）
```

## 一键构建
```
powershell -ExecutionPolicy Bypass -File android\build_apk.ps1
```
或手动分步：
```
# 1. 编译资源 + 链接基础 APK
aapt2 compile --dir res -o build\out\res.zip
aapt2 link -o build\out\base.apk --manifest AndroidManifest.xml -I <sdk>\platforms\android-34\android.jar --java build\gen --min-sdk-version 24 --target-sdk-version 34 build\out\res.zip

# 2. 编译 Java
javac -encoding UTF-8 -source 1.8 -target 1.8 -bootclasspath <sdk>\platforms\android-34\android.jar -d build\classes src\com\aidebate\app\MainActivity.java build\gen\com\aidebate\app\R.java

# 3. dex
d8 --release --min-api 24 --lib <sdk>\platforms\android-34\android.jar --output build\out\dex build\classes\com\aidebate\app\*.class

# 4. 打包（加入 classes.dex 与 assets/index.html，用 Python zipfile）
# 5. zipalign -f 4 unsigned.apk aligned.apk
# 6. apksigner sign --ks release.keystore --ks-pass pass:你的密码 --out AI辩论台_v2.7.apk aligned.apk
```

## 修改后需同步
改 `mobile/index.html` 后，**先复制到 `assets/index.html`，再重新执行打包步骤 4-6**。

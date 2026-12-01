#!/bin/bash
# يُشغَّل بعد "npx cap add android": يضيف الإضافات ومكوّن الطباعة
set -e
for p in filesystem share local-notifications app; do
  npm install --legacy-peer-deps "@capacitor/$p@latest-8" \
    || npm install --legacy-peer-deps "@capacitor/$p@^8.0.0" \
    || npm install --legacy-peer-deps "@capacitor/$p"
done
MAIN=$(find android/app/src/main/java -name MainActivity.java | head -1)
DIR=$(dirname "$MAIN")
PKG=$(grep -m1 '^package ' "$MAIN" | sed -E 's/^package ([^;]+);.*/\1/')
echo "package: $PKG"
sed "s/__PKG__/$PKG/g" native/PrintHtmlPlugin.java.txt > "$DIR/PrintHtmlPlugin.java"
# مشاركة ملف APK الحقيقي: منطق التحقق (جافا صرف) + الإضافة + مزوّد الملفات
sed "s/__PKG__/$PKG/g" native/ApkShareCore.java.txt > "$DIR/ApkShareCore.java"
sed "s/__PKG__/$PKG/g" native/ApkSharePlugin.java.txt > "$DIR/ApkSharePlugin.java"
sed "s/__PKG__/$PKG/g" native/ApkFileProvider.java.txt > "$DIR/ApkFileProvider.java"
sed "s/__PKG__/$PKG/g" native/MainActivity.java.txt > "$MAIN"
mkdir -p android/app/src/main/res/xml
cp native/apk_share_paths.xml android/app/src/main/res/xml/apk_share_paths.xml
MANIFEST=android/app/src/main/AndroidManifest.xml
# تسجيل مزوّد الملفات الخاص بمشاركة APK في AndroidManifest (مرة واحدة فقط)
PKG="$PKG" MANIFEST="$MANIFEST" python3 - <<'PYEOF'
import os
p = os.environ["MANIFEST"]; pkg = os.environ["PKG"]
s = open(p, encoding="utf-8").read()
if ".apkshare" not in s:
    block = (
        '\n        <provider\n'
        '            android:name="' + pkg + '.ApkFileProvider"\n'
        '            android:authorities="${applicationId}.apkshare"\n'
        '            android:exported="false"\n'
        '            android:grantUriPermissions="true">\n'
        '            <meta-data\n'
        '                android:name="android.support.FILE_PROVIDER_PATHS"\n'
        '                android:resource="@xml/apk_share_paths" />\n'
        '        </provider>\n    '
    )
    if "</application>" not in s:
        raise SystemExit("AndroidManifest.xml has no </application>")
    s = s.replace("</application>", block + "</application>", 1)
    open(p, "w", encoding="utf-8").write(s)
PYEOF
grep -q 'android:authorities="${applicationId}.apkshare"' "$MANIFEST" || { echo "::error::apkshare provider was not added to AndroidManifest.xml"; exit 1; }
grep -q 'ApkFileProvider' "$MANIFEST" || { echo "::error::ApkFileProvider missing in AndroidManifest.xml"; exit 1; }
test -f android/app/src/main/res/xml/apk_share_paths.xml || { echo "::error::apk_share_paths.xml missing"; exit 1; }
for PERM in POST_NOTIFICATIONS SCHEDULE_EXACT_ALARM RECEIVE_BOOT_COMPLETED; do
  if ! grep -q "android.permission.$PERM" "$MANIFEST"; then
    sed -i "s#</manifest>#    <uses-permission android:name=\"android.permission.$PERM\" />\n</manifest>#" "$MANIFEST"
  fi
done
grep "uses-permission" "$MANIFEST"
cat "$MANIFEST"
cat "$DIR/MainActivity.java"

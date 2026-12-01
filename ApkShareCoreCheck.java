package com.malaz.teacher.app;

import java.io.File;
import java.nio.file.Files;

/** مُشغِّل اختبار لـ ApkShareCore: يمرّ على كل ملف في المجلد، ويطبع نتيجة التحقق، وينسخ السليم إلى out/ */
public class ApkShareCoreCheck {
    public static void main(String[] a) throws Exception {
        File dir = new File(a[0]);
        File out = new File(dir, "out");
        out.mkdirs();
        File[] files = dir.listFiles();
        java.util.Arrays.sort(files);
        for (File f : files) {
            if (!f.isFile()) continue;
            try {
                ApkShareCore.Result r = ApkShareCore.verify(f);
                ApkShareCore.Result c = ApkShareCore.copyAndVerify(f, new File(out, f.getName()));
                System.out.println(f.getName() + "|OK|" + r.sha256 + "|" + r.size + "|" + c.sha256);
            } catch (ApkShareCore.ApkException e) {
                System.out.println(f.getName() + "|ERR|" + e.code);
            }
        }
        // ملف غير موجود
        try { ApkShareCore.verify(new File(dir, "does-not-exist.apk")); System.out.println("missing|OK"); }
        catch (ApkShareCore.ApkException e) { System.out.println("missing|ERR|" + e.code); }
        // الكتابة فوق نسخة قديمة موجودة + عدم ترك ملف .part
        File again = new File(out, "good.apk");
        ApkShareCore.copyAndVerify(new File(dir, "good.apk"), again);
        File[] left = out.listFiles((d, n) -> n.endsWith(".part"));
        System.out.println("part-files|" + (left == null ? 0 : left.length));
        System.out.println("splits|" + ApkShareCore.hasSplits(null) + "|" + ApkShareCore.hasSplits(new String[0]) + "|" + ApkShareCore.hasSplits(new String[]{"/x/split_config.apk"}));
        System.out.println("safe|" + ApkShareCore.safeFileName("malaz teacher/1.0?.apk") + "|" + ApkShareCore.safeFileName("") + "|" + ApkShareCore.safeFileName("x"));
        System.out.println("mime|" + ApkShareCore.MIME);
    }
}

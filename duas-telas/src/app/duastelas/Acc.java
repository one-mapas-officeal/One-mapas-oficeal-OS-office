package app.duastelas;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Path;
import android.view.accessibility.AccessibilityEvent;
import java.util.function.Consumer;

/** Android 13: captura e toque em OUTRA tela (displayId) — é o que permite controlar um app aberto na TV. */
public class Acc extends AccessibilityService {
    static Acc inst;

    @Override protected void onServiceConnected() { inst = this; }
    @Override public boolean onUnbind(Intent i) { inst = null; return super.onUnbind(i); }
    @Override public void onAccessibilityEvent(AccessibilityEvent e) {}
    @Override public void onInterrupt() {}

    // classe nomeada: o d8 do build-tools 33 quebra com classes anônimas
    static class Shot implements TakeScreenshotCallback {
        final Consumer<Bitmap> cb;
        Shot(Consumer<Bitmap> cb) { this.cb = cb; }
        @Override public void onSuccess(ScreenshotResult r) {
            cb.accept(Bitmap.wrapHardwareBuffer(r.getHardwareBuffer(), r.getColorSpace()));
        }
        @Override public void onFailure(int code) {}
    }

    void shot(int displayId, Consumer<Bitmap> cb) { takeScreenshot(displayId, getMainExecutor(), new Shot(cb)); }

    /** Toque (x0,y0 = x1,y1) ou arrasto, em pixels da tela da TV. */
    void gesture(int displayId, float x0, float y0, float x1, float y1, long ms) {
        Path p = new Path();
        p.moveTo(x0, y0);
        if (Math.abs(x1 - x0) + Math.abs(y1 - y0) > 20) p.lineTo(x1, y1);
        GestureDescription.Builder b = new GestureDescription.Builder();
        b.setDisplayId(displayId);
        b.addStroke(new GestureDescription.StrokeDescription(p, 0, Math.max(50, Math.min(ms, 2000))));
        dispatchGesture(b.build(), null, null);
    }
}

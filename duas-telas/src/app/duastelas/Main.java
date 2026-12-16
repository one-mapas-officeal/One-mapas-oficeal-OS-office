package app.duastelas;

import android.app.Activity;
import android.app.ActivityOptions;
import android.app.AlertDialog;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import java.util.List;
import android.app.Presentation;
import android.content.Context;
import android.content.Intent;
import android.hardware.display.DisplayManager;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Display;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.PixelCopy;
import android.view.Window;
import org.json.JSONObject;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.*;

/** Tela do celular: navegador próprio + controles do que vai para a TV (Presentation API). */
public class Main extends Activity implements DisplayManager.DisplayListener {
    static final int PICK_VIDEO = 1;
    DisplayManager dm;
    TvScreen tv;          // conteúdo atual na TV (null = nada)
    TextView status;
    WebView phoneWeb;
    ImageView mirror;
    LinearLayout phoneBox;
    boolean tabTv;        // aba TV aberta: espelho ocupa a tela toda
    boolean appMode;      // TV está mostrando um app (não a Presentation)
    Display appDisp;
    Bitmap appShot;
    float dx, dy; long dt;
    View tvControls;
    final Handler ui = new Handler(Looper.getMainLooper());
    final Runnable loop = this::tick;
    void tick() {
        if (appMode) {
            if (Acc.inst != null && appDisp != null) Acc.inst.shot(appDisp.getDisplayId(), b -> { appShot = b; mirror.setImageBitmap(b); });
            ui.postDelayed(loop, 700); // o Android limita screenshots a ~3 por segundo
            return;
        }
        if (tv == null) return;
        tv.snapshot(mirror, ui);
        ui.postDelayed(loop, 400);
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        dm = (DisplayManager) getSystemService(Context.DISPLAY_SERVICE);
        dm.registerDisplayListener(this, null);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(16, 16, 16, 16);

        status = new TextView(this);
        root.addView(status);
        root.addView(btn("Conectar TV (Transmitir / Smart View)", v ->
            startActivity(new Intent(Settings.ACTION_CAST_SETTINGS))));
        root.addView(btn("Abrir app na TV", v -> pickApp()));
        LinearLayout tabs = new LinearLayout(this);
        tabs.addView(btn("Aba Celular", v -> tab(false)), new LinearLayout.LayoutParams(0, -2, 1));
        tabs.addView(btn("Aba TV (ver e clicar)", v -> tab(true)), new LinearLayout.LayoutParams(0, -2, 1));
        root.addView(tabs);
        root.addView(btn("Escolher vídeo para a TV", v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("video/*").addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(i, PICK_VIDEO);
        }));

        EditText tvUrl = new EditText(this);
        tvUrl.setHint("Site para a TV (ex: youtube.com)");
        tvUrl.setSingleLine(true);
        root.addView(tvUrl);
        root.addView(btn("Mostrar site na TV", v -> showOnTv(null, norm(tvUrl.getText().toString()))));

        LinearLayout row = new LinearLayout(this);
        row.addView(btn("Play/Pausa", v -> { if (tv != null) tv.toggle(); }), new LinearLayout.LayoutParams(0, -2, 1));
        row.addView(btn("Parar TV", v -> stopTv()), new LinearLayout.LayoutParams(0, -2, 1));
        root.addView(row);

        // Espelho da TV: vê a tela da TV e toca nela para controlar (só site; vídeo só espelha).
        mirror = new ImageView(this);
        mirror.setBackgroundColor(0xFF000000);
        mirror.setVisibility(View.GONE);
        mirror.setOnTouchListener((v, e) -> { if (appMode) appTouch(e); else if (tv != null) tv.touch(e, mirror); return true; });
        LinearLayout tvc = new LinearLayout(this);
        tvc.setOrientation(LinearLayout.VERTICAL);
        tvc.setVisibility(View.GONE);
        tvControls = tvc;
        LinearLayout r2 = new LinearLayout(this);
        r2.addView(btn("Voltar", v -> { if (tv != null) tv.key(KeyEvent.KEYCODE_BACK); }), new LinearLayout.LayoutParams(0, -2, 1));
        r2.addView(btn("Recarregar", v -> { if (tv != null) tv.reload(); }), new LinearLayout.LayoutParams(0, -2, 1));
        r2.addView(btn("Apagar", v -> { if (tv != null) tv.key(KeyEvent.KEYCODE_DEL); }), new LinearLayout.LayoutParams(0, -2, 1));
        r2.addView(btn("Enter", v -> { if (tv != null) tv.key(KeyEvent.KEYCODE_ENTER); }), new LinearLayout.LayoutParams(0, -2, 1));
        tvc.addView(r2);
        EditText typ = new EditText(this);
        typ.setHint("Digitar na TV (toque no campo da TV antes)");
        typ.setSingleLine(true);
        typ.setImeOptions(EditorInfo.IME_ACTION_SEND);
        typ.setOnEditorActionListener((t, a, e) -> { if (tv != null) tv.type(t.getText().toString()); t.setText(""); return true; });
        tvc.addView(typ);
        root.addView(tvc);
        root.addView(mirror, new LinearLayout.LayoutParams(-1, 0, 1));

        // Metade do celular: outra coisa, independente da TV.
        phoneBox = new LinearLayout(this);
        phoneBox.setOrientation(LinearLayout.VERTICAL);
        EditText phoneUrl = new EditText(this);
        phoneUrl.setHint("Site só no celular");
        phoneUrl.setSingleLine(true);
        phoneUrl.setImeOptions(EditorInfo.IME_ACTION_GO);
        phoneBox.addView(phoneUrl);
        phoneWeb = new WebView(this);
        phoneWeb.getSettings().setJavaScriptEnabled(true);
        phoneWeb.setWebViewClient(new WebViewClient());
        phoneWeb.loadUrl("https://www.google.com");
        phoneUrl.setOnEditorActionListener((t, a, e) -> { phoneWeb.loadUrl(norm(t.getText().toString())); return true; });
        phoneBox.addView(phoneWeb, new LinearLayout.LayoutParams(-1, 0, 1));
        root.addView(phoneBox, new LinearLayout.LayoutParams(-1, 0, 1));

        setContentView(root);
        refresh();
    }

    Button btn(String t, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(t);
        b.setOnClickListener(l);
        return b;
    }

    static String norm(String u) {
        u = u.trim();
        if (u.isEmpty()) return "about:blank";
        return u.contains("://") ? u : "https://" + u;
    }

    /** Segunda tela de apresentação (HDMI, Miracast, Cast) — nunca a tela do próprio celular. */
    Display tvDisplay() {
        Display[] d = dm.getDisplays(DisplayManager.DISPLAY_CATEGORY_PRESENTATION);
        return d.length > 0 ? d[0] : null;
    }

    void refresh() {
        Display d = tvDisplay();
        status.setText(d == null ? "TV: não conectada" : "TV conectada: " + d.getName());
        if (d == null) stopTv();
    }

    void showOnTv(Uri video, String url) {
        Display d = tvDisplay();
        if (d == null) { Toast.makeText(this, "Conecte a TV primeiro", Toast.LENGTH_SHORT).show(); return; }
        stopTv();
        tv = new TvScreen(this, d, video, url);
        tv.show();
        tab(true);
    }

    void tab(boolean toTv) {
        tabTv = toTv;
        if (tabTv && appMode && Acc.inst == null) {
            Toast.makeText(this, "Ative \"Duas Telas\" em Acessibilidade para ver/clicar no app da TV", Toast.LENGTH_LONG).show();
            startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
            tabTv = false;
        }
        boolean show = tabTv && (tv != null || appMode);
        if (tabTv && !show) Toast.makeText(this, "Nada aberto na TV ainda", Toast.LENGTH_SHORT).show();
        mirror.setVisibility(show ? View.VISIBLE : View.GONE);
        tvControls.setVisibility(show && tv != null && tv.web != null ? View.VISIBLE : View.GONE);
        phoneBox.setVisibility(show ? View.GONE : View.VISIBLE);
        ui.removeCallbacks(loop);
        if (show) ui.post(loop);
    }

    void stopTv() {
        appMode = false;
        if (tv != null) { tv.dismiss(); tv = null; }
        tab(false);
    }

    /** Lista os apps e abre o escolhido na tela da TV (ActivityOptions.setLaunchDisplayId). */
    void pickApp() {
        Display d = tvDisplay();
        if (d == null) { Toast.makeText(this, "Conecte a TV primeiro", Toast.LENGTH_SHORT).show(); return; }
        PackageManager pm = getPackageManager();
        List<ResolveInfo> apps = pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0);
        apps.sort((a, b) -> a.loadLabel(pm).toString().compareToIgnoreCase(b.loadLabel(pm).toString()));
        String[] names = new String[apps.size()];
        for (int i = 0; i < names.length; i++) names[i] = apps.get(i).loadLabel(pm).toString();
        new AlertDialog.Builder(this).setTitle("App na TV").setItems(names, (dlg, i) -> {
            stopTv();
            Intent it = pm.getLaunchIntentForPackage(apps.get(i).activityInfo.packageName);
            if (it == null) return;
            it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
            ActivityOptions o = ActivityOptions.makeBasic();
            o.setLaunchDisplayId(d.getDisplayId());
            try { startActivity(it, o.toBundle()); } catch (Exception e) {
                Toast.makeText(this, "A TV recusou abrir o app: " + e.getMessage(), Toast.LENGTH_LONG).show(); return;
            }
            appMode = true; appDisp = d; // celular segue normal; espelho só se o usuário pedir
        }).show();
    }

    /** Toque/arrasto no espelho vira gesto na tela da TV (via serviço de acessibilidade, API 33). */
    void appTouch(MotionEvent e) {
        if (appShot == null || Acc.inst == null || appDisp == null) return;
        float s = Math.min((float) mirror.getWidth() / appShot.getWidth(), (float) mirror.getHeight() / appShot.getHeight());
        float ox = (mirror.getWidth() - appShot.getWidth() * s) / 2, oy = (mirror.getHeight() - appShot.getHeight() * s) / 2;
        float x = (e.getX() - ox) / s, y = (e.getY() - oy) / s;
        if (e.getAction() == MotionEvent.ACTION_DOWN) { dx = x; dy = y; dt = e.getEventTime(); }
        else if (e.getAction() == MotionEvent.ACTION_UP) Acc.inst.gesture(appDisp.getDisplayId(), dx, dy, x, y, e.getEventTime() - dt);
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        if (req == PICK_VIDEO && res == RESULT_OK && data != null) showOnTv(data.getData(), null);
    }

    @Override public void onDisplayAdded(int id) { runOnUiThread(this::refresh); }
    @Override public void onDisplayRemoved(int id) { runOnUiThread(this::refresh); }
    @Override public void onDisplayChanged(int id) {}
    @Override protected void onDestroy() { dm.unregisterDisplayListener(this); stopTv(); super.onDestroy(); }

    /** O que aparece na TV: vídeo ou site, em tela cheia. */
    static class TvScreen extends Presentation {
        final Uri video; final String url;
        VideoView vv;
        WebView web;
        Bitmap last;
        boolean copying;
        TvScreen(Context c, Display d, Uri video, String url) { super(c, d); this.video = video; this.url = url; }

        @Override protected void onCreate(Bundle b) {
            super.onCreate(b);
            if (video != null) {
                vv = new VideoView(getContext());
                vv.setVideoURI(video);
                vv.setOnPreparedListener(m -> vv.start());
                setContentView(vv, new ViewGroup.LayoutParams(-1, -1));
            } else {
                WebView w = web = new WebView(getContext());
                w.getSettings().setJavaScriptEnabled(true);
                w.getSettings().setMediaPlaybackRequiresUserGesture(false);
                w.setWebViewClient(new WebViewClient());
                w.loadUrl(url);
                setContentView(w);
            }
        }
        void key(int code) {
            if (web == null) return;
            web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, code));
            web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, code));
        }
        void reload() { if (web != null) web.reload(); }
        void type(String t) {
            if (web != null) web.evaluateJavascript("(function(t){var a=document.activeElement;if(a){a.value=(a.value||'')+t;"
                + "a.dispatchEvent(new Event('input',{bubbles:true}));}})(" + JSONObject.quote(t) + ")", null);
        }
        /** Copia a janela da TV para o ImageView do celular (API 26+). */
        void snapshot(ImageView iv, Handler h) {
            Window w = getWindow();
            if (copying || w == null || w.getDecorView().getWidth() == 0) return;
            Bitmap b = Bitmap.createBitmap(w.getDecorView().getWidth() / 2, w.getDecorView().getHeight() / 2, Bitmap.Config.ARGB_8888);
            copying = true;
            try {
                PixelCopy.request(w, b, r -> {
                    copying = false;
                    if (r == PixelCopy.SUCCESS) { last = b; iv.setImageBitmap(b); }
                }, h);
            } catch (IllegalArgumentException e) { copying = false; }
        }
        /** Toque no espelho vira toque na página da TV. */
        void touch(MotionEvent e, ImageView iv) {
            if (web == null || last == null) return;
            float s = Math.min((float) iv.getWidth() / last.getWidth(), (float) iv.getHeight() / last.getHeight());
            float ox = (iv.getWidth() - last.getWidth() * s) / 2, oy = (iv.getHeight() - last.getHeight() * s) / 2;
            float k = (float) web.getWidth() / last.getWidth();
            MotionEvent m = MotionEvent.obtain(e);
            m.setLocation(Math.max(0, Math.min(web.getWidth() - 1, (e.getX() - ox) / s * k)),
                          Math.max(0, Math.min(web.getHeight() - 1, (e.getY() - oy) / s * k)));
            web.dispatchTouchEvent(m);
            m.recycle();
        }
        void toggle() { if (vv != null) { if (vv.isPlaying()) vv.pause(); else vv.start(); } }
    }
}

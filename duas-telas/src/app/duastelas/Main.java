package app.duastelas;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.content.Intent;
import android.hardware.display.DisplayManager;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Display;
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

        // Metade do celular: outra coisa, independente da TV.
        EditText phoneUrl = new EditText(this);
        phoneUrl.setHint("Site só no celular");
        phoneUrl.setSingleLine(true);
        phoneUrl.setImeOptions(EditorInfo.IME_ACTION_GO);
        root.addView(phoneUrl);
        phoneWeb = new WebView(this);
        phoneWeb.getSettings().setJavaScriptEnabled(true);
        phoneWeb.setWebViewClient(new WebViewClient());
        phoneWeb.loadUrl("https://www.google.com");
        phoneUrl.setOnEditorActionListener((t, a, e) -> { phoneWeb.loadUrl(norm(t.getText().toString())); return true; });
        root.addView(phoneWeb, new LinearLayout.LayoutParams(-1, 0, 1));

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
    }

    void stopTv() { if (tv != null) { tv.dismiss(); tv = null; } }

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
        TvScreen(Context c, Display d, Uri video, String url) { super(c, d); this.video = video; this.url = url; }

        @Override protected void onCreate(Bundle b) {
            super.onCreate(b);
            if (video != null) {
                vv = new VideoView(getContext());
                vv.setVideoURI(video);
                vv.setOnPreparedListener(m -> vv.start());
                setContentView(vv, new ViewGroup.LayoutParams(-1, -1));
            } else {
                WebView w = new WebView(getContext());
                w.getSettings().setJavaScriptEnabled(true);
                w.getSettings().setMediaPlaybackRequiresUserGesture(false);
                w.setWebViewClient(new WebViewClient());
                w.loadUrl(url);
                setContentView(w);
            }
        }
        void toggle() { if (vv != null) { if (vv.isPlaying()) vv.pause(); else vv.start(); } }
    }
}

package br.com.onemapas.isorunner;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;

/** Abre iso-runner.html (emulador v86) num WebView e deixa escolher a ISO no seletor de arquivos do Android. */
public class MainActivity extends Activity {
    private static final int PEDIDO_ARQUIVO = 1;
    private WebView web;
    private ValueCallback<Uri[]> retorno;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView w, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (retorno != null) retorno.onReceiveValue(null);
                retorno = cb;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                startActivityForResult(Intent.createChooser(i, "Escolha a ISO"), PEDIDO_ARQUIVO);
                return true;
            }
        });
        web.loadUrl("file:///android_asset/iso-runner.html");
    }

    @Override protected void onActivityResult(int req, int res, Intent d) {
        if (req != PEDIDO_ARQUIVO || retorno == null) return;
        Uri[] r = null;
        if (res == RESULT_OK && d != null && d.getData() != null) r = new Uri[]{d.getData()};
        retorno.onReceiveValue(r);
        retorno = null;
    }

    @Override public void onBackPressed() { moveTaskToBack(true); }
}

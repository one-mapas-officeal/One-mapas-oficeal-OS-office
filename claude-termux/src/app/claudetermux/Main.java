package app.claudetermux;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.provider.DocumentsContract;
import android.view.Gravity;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.nio.file.Paths;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.json.*;

public class Main extends Activity {
  static final String PERM = "com.termux.permission.RUN_COMMAND";
  static final String MODEL = "claude-sonnet-5-5";
  static final String SYSTEM = "Você é um assistente dentro de um app Android. Fale em português do Brasil. "
    + "Você tem a ferramenta bash, que roda comandos no Termux dentro da pasta escolhida pelo usuário. "
    + "Trabalhe só dentro dessa pasta; use caminhos relativos. Fora dela o usuário será perguntado antes de cada comando. "
    + "Não peça permissão por conta própria: apenas execute.";
  // Comandos que mexem fora da pasta sem citar caminho.
  static final Set<String> ASK = new HashSet<>(Arrays.asList(
    "pkg", "apt", "apt-get", "dpkg", "sudo", "su", "pip", "pip3", "eval", "source", "termux-setup-storage"));
  static final AtomicInteger REQ = new AtomicInteger();

  SharedPreferences sp;
  EditText key, dir, in;
  TextView log;
  ScrollView sv;
  final JSONArray msgs = new JSONArray();
  volatile boolean busy;
  volatile String folder, apiKey;

  @Override protected void onCreate(Bundle s) {
    super.onCreate(s);
    sp = getSharedPreferences("p", 0);
    if (checkSelfPermission(PERM) != 0) requestPermissions(new String[]{PERM}, 1);

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setPadding(24, 48, 24, 24);

    key = new EditText(this);
    key.setHint("Chave da API Anthropic (sk-ant-...)");
    key.setInputType(0x81); // texto + senha
    key.setText(sp.getString("key", ""));
    root.addView(key);

    LinearLayout row = new LinearLayout(this);
    dir = new EditText(this);
    dir.setHint("Pasta (caminho no Termux)");
    dir.setText(sp.getString("dir", ""));
    row.addView(dir, new LinearLayout.LayoutParams(0, -2, 1));
    Button pick = new Button(this);
    pick.setText("Escolher pasta");
    pick.setOnClickListener(v -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 2));
    row.addView(pick);
    root.addView(row);

    log = new TextView(this);
    log.setTextIsSelectable(true);
    sv = new ScrollView(this);
    sv.addView(log);
    root.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));

    LinearLayout bar = new LinearLayout(this);
    bar.setGravity(Gravity.CENTER_VERTICAL);
    in = new EditText(this);
    in.setHint("Fale com o Claude");
    bar.addView(in, new LinearLayout.LayoutParams(0, -2, 1));
    Button send = new Button(this);
    send.setText("Enviar");
    send.setOnClickListener(v -> send());
    bar.addView(send);
    root.addView(bar);
    setContentView(root);

    say("Antes de usar: no Termux rode  termux-setup-storage  e coloque  allow-external-apps=true  em ~/.termux/termux.properties (depois feche e abra o Termux).");
  }

  @Override protected void onActivityResult(int rc, int res, Intent d) {
    if (rc != 2 || d == null || d.getData() == null) return;
    // content://...tree/primary%3AFoo -> /storage/emulated/0/Foo
    String[] p = DocumentsContract.getTreeDocumentId(d.getData()).split(":", 2);
    String base = p[0].equals("primary") ? "/storage/emulated/0" : "/storage/" + p[0];
    dir.setText(p.length > 1 && !p[1].isEmpty() ? base + "/" + p[1] : base);
  }

  void send() {
    String t = in.getText().toString().trim();
    folder = dir.getText().toString().trim();
    apiKey = key.getText().toString().trim();
    if (busy || t.isEmpty()) return;
    if (apiKey.isEmpty() || !folder.startsWith("/")) { toast("Informe a chave e a pasta (caminho absoluto)."); return; }
    sp.edit().putString("key", apiKey).putString("dir", folder).apply();
    in.setText("");
    say("Você: " + t);
    try { msgs.put(new JSONObject().put("role", "user").put("content", t)); } catch (JSONException e) { return; }
    new Thread(this::loop).start();
  }

  void loop() {
    busy = true;
    try {
      for (int n = 0; n < 25; n++) {
        JSONObject r = api();
        JSONArray c = r.getJSONArray("content");
        msgs.put(new JSONObject().put("role", "assistant").put("content", c));
        JSONArray results = new JSONArray();
        for (int j = 0; j < c.length(); j++) {
          JSONObject b = c.getJSONObject(j);
          String type = b.getString("type");
          if (type.equals("text")) say("Claude: " + b.getString("text"));
          else if (type.equals("tool_use"))
            results.put(new JSONObject().put("type", "tool_result").put("tool_use_id", b.getString("id"))
              .put("content", run(b.getJSONObject("input").optString("command"))));
        }
        if (results.length() == 0) break;
        msgs.put(new JSONObject().put("role", "user").put("content", results));
      }
    } catch (Exception e) {
      say("Erro: " + e.getMessage());
    } finally { busy = false; }
  }

  JSONObject api() throws Exception {
    JSONObject tool = new JSONObject().put("name", "bash").put("description", "Roda um comando bash no Termux, na pasta do usuário.")
      .put("input_schema", new JSONObject().put("type", "object")
        .put("properties", new JSONObject().put("command", new JSONObject().put("type", "string")))
        .put("required", new JSONArray().put("command")));
    JSONObject body = new JSONObject().put("model", MODEL).put("max_tokens", 4096).put("system", SYSTEM)
      .put("tools", new JSONArray().put(tool)).put("messages", msgs);
    HttpURLConnection h = (HttpURLConnection) new URL("https://api.anthropic.com/v1/messages").openConnection();
    h.setRequestMethod("POST");
    h.setDoOutput(true);
    h.setReadTimeout(120000);
    h.setRequestProperty("x-api-key", apiKey);
    h.setRequestProperty("anthropic-version", "2023-06-01");
    h.setRequestProperty("content-type", "application/json");
    h.getOutputStream().write(body.toString().getBytes("UTF-8"));
    InputStream is = h.getResponseCode() < 400 ? h.getInputStream() : h.getErrorStream();
    String s = new Scanner(is, "UTF-8").useDelimiter("\\A").next();
    if (h.getResponseCode() >= 400) throw new IOException("API " + h.getResponseCode() + ": " + s);
    return new JSONObject(s);
  }

  String run(String cmd) {
    if (outside(cmd, folder) && !ask(cmd)) { say("(negado) $ " + cmd); return "O usuário negou este comando."; }
    say("$ " + cmd);
    String id = UUID.randomUUID().toString();
    BlockingQueue<Bundle> q = new LinkedBlockingQueue<>();
    ResultReceiver.Q.put(id, q);
    try {
      PendingIntent pi = PendingIntent.getBroadcast(this, REQ.incrementAndGet(),
        new Intent(this, ResultReceiver.class).putExtra("id", id),
        PendingIntent.FLAG_MUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
      startService(new Intent("com.termux.RUN_COMMAND").setClassName("com.termux", "com.termux.app.RunCommandService")
        .putExtra("com.termux.RUN_COMMAND_PATH", "/data/data/com.termux/files/usr/bin/bash")
        .putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"-c", cmd})
        .putExtra("com.termux.RUN_COMMAND_WORKDIR", folder)
        .putExtra("com.termux.RUN_COMMAND_BACKGROUND", true)
        .putExtra("com.termux.RUN_COMMAND_PENDING_INTENT", pi));
      Bundle b = q.poll(120, TimeUnit.SECONDS);
      if (b == null) return "Tempo esgotado (120 s) esperando o Termux.";
      String out = "saída:\n" + b.getString("stdout", "") + "\nerros:\n" + b.getString("stderr", "")
        + "\ncódigo: " + b.getInt("exitCode", -1)
        + (b.getInt("err", -1) > 0 ? "\nfalha do Termux: " + b.getString("errmsg") : "");
      if (out.length() > 8000) out = out.substring(0, 8000) + "\n[cortado]";
      say(out.length() > 1500 ? out.substring(0, 1500) + "\n[cortado na tela]" : out);
      return out;
    } catch (Exception e) {
      ResultReceiver.Q.remove(id);
      return "Não consegui chamar o Termux (" + e + "). Confira a permissão RUN_COMMAND e allow-external-apps=true.";
    }
  }

  /** Heurística: true se o comando parece tocar algo fora da pasta. Não vê dentro de scripts nem symlinks. */
  static boolean outside(String cmd, String dir) {
    if (cmd.contains("$") || cmd.contains("`")) return true; // expansão: não dá para saber o destino
    for (String t : cmd.split("[\\s;|&<>()]+")) {
      t = t.replaceAll("^['\"]+|['\"]+$", "");
      if (t.contains("=")) t = t.substring(t.indexOf('=') + 1);
      if (t.isEmpty() || t.equals("/dev/null")) continue;
      if (ASK.contains(t) || t.startsWith("~")) return true;
      String p = Paths.get(t.startsWith("/") ? t : dir + "/" + t).normalize().toString();
      if (!p.equals(dir) && !p.startsWith(dir + "/")) return true;
    }
    return false;
  }

  boolean ask(String cmd) {
    CountDownLatch l = new CountDownLatch(1);
    boolean[] ok = {false};
    runOnUiThread(() -> new AlertDialog.Builder(this).setTitle("Fora da pasta escolhida")
      .setMessage("Permitir este comando?\n\n" + cmd).setCancelable(false)
      .setPositiveButton("Permitir", (d, w) -> { ok[0] = true; l.countDown(); })
      .setNegativeButton("Negar", (d, w) -> l.countDown()).show());
    try { l.await(); } catch (InterruptedException e) { return false; }
    return ok[0];
  }

  void say(String s) {
    runOnUiThread(() -> { log.append(s + "\n\n"); sv.post(() -> sv.fullScroll(ScrollView.FOCUS_DOWN)); });
  }

  void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }
}

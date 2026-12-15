package app.claudetermux;

import android.app.*;
import android.content.*;
import android.os.*;
import android.provider.DocumentsContract;
import android.view.Gravity;
import android.widget.*;
import java.io.InputStream;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.json.*;

/** Chat que roda o Claude Code (já logado no proot Ubuntu do Termux) na pasta escolhida. Sem chave de API. */
public class Main extends Activity {
  static final String PERM = "com.termux.permission.RUN_COMMAND";
  static final String TERMUX_BIN = "/data/data/com.termux/files/usr/bin/";
  static final AtomicInteger REQ = new AtomicInteger();

  SharedPreferences sp;
  EditText dir, in;
  TextView log;
  ScrollView sv;
  String session = "";
  volatile boolean busy;

  @Override protected void onCreate(Bundle s) {
    super.onCreate(s);
    sp = getSharedPreferences("p", 0);
    if (checkSelfPermission(PERM) != 0) requestPermissions(new String[]{PERM}, 1);

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setPadding(24, 48, 24, 24);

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

    say("Antes de usar: (1) no Termux rode termux-setup-storage; (2) ponha allow-external-apps=true em ~/.termux/termux.properties e reabra o Termux; "
      + "(3) tenha o Claude Code logado em proot-distro login ubuntu.");
  }

  @Override protected void onActivityResult(int rc, int res, Intent d) {
    if (rc != 2 || d == null || d.getData() == null) return;
    // tree/primary:Foo -> /storage/emulated/0/Foo
    String[] p = DocumentsContract.getTreeDocumentId(d.getData()).split(":", 2);
    String base = p[0].equals("primary") ? "/storage/emulated/0" : "/storage/" + p[0];
    dir.setText(p.length > 1 && !p[1].isEmpty() ? base + "/" + p[1] : base);
    session = ""; // pasta nova = conversa nova
  }

  void send() {
    String t = in.getText().toString().trim(), folder = dir.getText().toString().trim();
    if (busy || t.isEmpty()) return;
    if (!folder.startsWith("/")) { Toast.makeText(this, "Informe a pasta (caminho absoluto).", Toast.LENGTH_LONG).show(); return; }
    sp.edit().putString("dir", folder).apply();
    in.setText("");
    say("Você: " + t);
    new Thread(() -> chat(folder, t)).start();
  }

  void chat(String folder, String msg) {
    busy = true;
    try {
      boolean allow = false;
      for (int n = 0; n < 5; n++) {
        String out = exec(folder, msg, allow);
        JSONObject r = parse(out);
        if (r == null) { say("Resposta inesperada:\n" + cut(out, 1500)); return; }
        session = r.optString("session_id", session);
        say("Claude: " + r.optString("result"));
        // Comandos que o hook mandou perguntar (fora da pasta).
        JSONArray den = r.optJSONArray("permission_denials");
        StringBuilder cmds = new StringBuilder();
        for (int i = 0; den != null && i < den.length(); i++) {
          JSONObject in = den.getJSONObject(i).optJSONObject("tool_input");
          if (in != null && in.has("command")) cmds.append(in.getString("command")).append("\n");
        }
        if (cmds.length() == 0 || !ask(cmds.toString())) return;
        allow = true;
        msg = "O usuário autorizou rodar fora da pasta. Execute agora o que ficou pendente.";
      }
    } catch (Exception e) {
      say("Erro: " + e.getMessage());
    } finally { busy = false; }
  }

  String exec(String folder, String msg, boolean allow) throws Exception {
    String id = UUID.randomUUID().toString();
    BlockingQueue<Bundle> q = new LinkedBlockingQueue<>();
    ResultReceiver.Q.put(id, q);
    try {
      PendingIntent pi = PendingIntent.getBroadcast(this, REQ.incrementAndGet(),
        new Intent(this, ResultReceiver.class).putExtra("id", id),
        PendingIntent.FLAG_MUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
      startService(new Intent("com.termux.RUN_COMMAND").setClassName("com.termux", "com.termux.app.RunCommandService")
        .putExtra("com.termux.RUN_COMMAND_PATH", TERMUX_BIN + "proot-distro")
        .putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"login", "ubuntu", "--shared-tmp",
          "--bind", folder + ":" + folder, "--", "bash", "-lc", asset("run.sh"), "_",
          folder, msg, session, allow ? "1" : "0", asset("guard.sh")})
        .putExtra("com.termux.RUN_COMMAND_BACKGROUND", true)
        .putExtra("com.termux.RUN_COMMAND_PENDING_INTENT", pi));
    } catch (Exception e) {
      ResultReceiver.Q.remove(id);
      throw new Exception("Não consegui chamar o Termux (" + e + "). Confira a permissão e allow-external-apps=true.");
    }
    Bundle b = q.poll(15, TimeUnit.MINUTES);
    if (b == null) throw new Exception("Tempo esgotado (15 min).");
    if (b.getInt("err", -1) > 0) throw new Exception("Falha do Termux: " + b.getString("errmsg"));
    return b.getString("stdout", "") + (b.getInt("exitCode", 0) != 0 ? "\n" + b.getString("stderr", "") : "");
  }

  /** O proot pode imprimir avisos antes; o JSON do Claude é a última linha que começa com '{'. */
  static JSONObject parse(String out) {
    String[] ls = out.split("\n");
    for (int i = ls.length - 1; i >= 0; i--)
      if (ls[i].startsWith("{")) try { return new JSONObject(ls[i]); } catch (JSONException e) { return null; }
    return null;
  }

  String asset(String n) throws Exception {
    try (InputStream is = getAssets().open(n)) { return new Scanner(is, "UTF-8").useDelimiter("\\A").next(); }
  }

  boolean ask(String cmds) {
    CountDownLatch l = new CountDownLatch(1);
    boolean[] ok = {false};
    runOnUiThread(() -> new AlertDialog.Builder(this).setTitle("Fora da pasta escolhida")
      .setMessage("O Claude quer rodar:\n\n" + cmds + "\nPermitir?").setCancelable(false)
      .setPositiveButton("Permitir", (d, w) -> { ok[0] = true; l.countDown(); })
      .setNegativeButton("Negar", (d, w) -> l.countDown()).show());
    try { l.await(); } catch (InterruptedException e) { return false; }
    return ok[0];
  }

  static String cut(String s, int n) { return s.length() > n ? s.substring(0, n) + "\n[cortado]" : s; }

  void say(String s) {
    runOnUiThread(() -> { log.append(s + "\n\n"); sv.post(() -> sv.fullScroll(ScrollView.FOCUS_DOWN)); });
  }
}

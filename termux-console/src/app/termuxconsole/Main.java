package app.termuxconsole;

import android.app.*;
import android.content.*;
import android.graphics.Typeface;
import android.os.*;
import android.view.Gravity;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Vários terminais que rodam comandos no Termux (RUN_COMMAND) e mostram o console de cada um. */
public class Main extends Activity {
  static final String PERM = "com.termux.permission.RUN_COMMAND";
  static final String BIN = "/data/data/com.termux/files/usr/bin/";
  static final String HOME = "/data/data/com.termux/files/home";
  static final String MARK = "__TC__";
  static final AtomicInteger REQ = new AtomicInteger();

  static class Term { String name, cwd = HOME; StringBuilder log = new StringBuilder(); volatile boolean busy; }

  final List<Term> terms = new ArrayList<>();
  Term cur;
  int count;
  LinearLayout tabs;
  TextView out, prompt;
  ScrollView sv;
  EditText in;

  @Override protected void onCreate(Bundle s) {
    super.onCreate(s);
    if (checkSelfPermission(PERM) != 0) requestPermissions(new String[]{PERM}, 1);

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setPadding(16, 40, 16, 16);

    LinearLayout top = new LinearLayout(this);
    HorizontalScrollView hs = new HorizontalScrollView(this);
    tabs = new LinearLayout(this);
    hs.addView(tabs);
    top.addView(hs, new LinearLayout.LayoutParams(0, -2, 1));
    Button plus = new Button(this);
    plus.setText("+ Novo");
    plus.setOnClickListener(v -> add());
    top.addView(plus);
    root.addView(top);

    out = new TextView(this);
    out.setTypeface(Typeface.MONOSPACE);
    out.setTextSize(12);
    out.setTextIsSelectable(true);
    sv = new ScrollView(this);
    sv.addView(out);
    root.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));

    prompt = new TextView(this);
    prompt.setTypeface(Typeface.MONOSPACE);
    root.addView(prompt);
    LinearLayout bar = new LinearLayout(this);
    bar.setGravity(Gravity.CENTER_VERTICAL);
    in = new EditText(this);
    in.setHint("comando");
    in.setSingleLine();
    in.setImeOptions(EditorInfo.IME_ACTION_SEND);
    in.setOnEditorActionListener((v, a, e) -> { run(); return true; });
    bar.addView(in, new LinearLayout.LayoutParams(0, -2, 1));
    Button go = new Button(this);
    go.setText("Executar");
    go.setOnClickListener(v -> run());
    bar.addView(go);
    root.addView(bar);
    setContentView(root);

    add();
    say(cur, "Antes: no Termux ponha allow-external-apps=true em ~/.termux/termux.properties e reabra o Termux.\n"
      + "Toque numa aba para trocar; segure para fechar. A saída aparece quando o comando termina.\n");
  }

  void add() {
    Term t = new Term();
    t.name = "T" + (++count);
    terms.add(t);
    show(t);
  }

  void show(Term t) {
    cur = t;
    tabs.removeAllViews();
    for (Term x : terms) {
      Button b = new Button(this);
      b.setText(x.name + (x.busy ? " …" : ""));
      b.setEnabled(x != t);
      b.setOnClickListener(v -> show(x));
      b.setOnLongClickListener(v -> {
        if (terms.size() > 1) { terms.remove(x); show(x == cur ? terms.get(0) : cur); }
        return true;
      });
      tabs.addView(b);
    }
    out.setText(t.log);
    prompt.setText(t.cwd + " $");
    sv.post(() -> sv.fullScroll(ScrollView.FOCUS_DOWN));
  }

  void say(Term t, String s) {
    runOnUiThread(() -> {
      t.log.append(s);
      if (t == cur) { out.setText(t.log); sv.post(() -> sv.fullScroll(ScrollView.FOCUS_DOWN)); }
    });
  }

  void run() {
    Term t = cur;
    String cmd = in.getText().toString().trim();
    if (cmd.isEmpty() || t.busy) return;
    in.setText("");
    t.busy = true;
    show(t);
    say(t, t.cwd + " $ " + cmd + "\n");
    new Thread(() -> {
      try {
        String o = exec(t.cwd, cmd);
        int i = o.lastIndexOf(MARK);
        if (i >= 0) { // marcador: __TC__<exit>|<cwd>
          String[] m = o.substring(i + MARK.length()).trim().split("\\|", 2);
          o = o.substring(0, i);
          if (m.length == 2) t.cwd = m[1];
          say(t, o + (o.endsWith("\n") || o.isEmpty() ? "" : "\n") + "[exit " + m[0] + "]\n\n");
        } else say(t, o + "\n");
      } catch (Exception e) {
        say(t, "Erro: " + e.getMessage() + "\n\n");
      } finally {
        t.busy = false;
        runOnUiThread(() -> show(cur));
      }
    }).start();
  }

  String exec(String cwd, String cmd) throws Exception {
    String id = UUID.randomUUID().toString();
    BlockingQueue<Bundle> q = new LinkedBlockingQueue<>();
    ResultReceiver.Q.put(id, q);
    try {
      PendingIntent pi = PendingIntent.getBroadcast(this, REQ.incrementAndGet(),
        new Intent(this, ResultReceiver.class).putExtra("id", id),
        PendingIntent.FLAG_MUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
      startService(new Intent("com.termux.RUN_COMMAND").setClassName("com.termux", "com.termux.app.RunCommandService")
        .putExtra("com.termux.RUN_COMMAND_PATH", BIN + "bash")
        .putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"-c",
          "cd \"$1\" 2>&1; eval \"$2\"; c=$?; echo; echo \"" + MARK + "$c|$PWD\"", "_", cwd, cmd})
        .putExtra("com.termux.RUN_COMMAND_BACKGROUND", true)
        .putExtra("com.termux.RUN_COMMAND_PENDING_INTENT", pi));
    } catch (Exception e) {
      ResultReceiver.Q.remove(id);
      throw new Exception("Não consegui chamar o Termux (" + e + "). Confira a permissão e allow-external-apps=true.");
    }
    Bundle b = q.poll(30, TimeUnit.MINUTES);
    if (b == null) throw new Exception("Tempo esgotado (30 min).");
    if (b.getInt("err", -1) > 0) throw new Exception("Falha do Termux: " + b.getString("errmsg"));
    return b.getString("stdout", "") + b.getString("stderr", "");
  }
}

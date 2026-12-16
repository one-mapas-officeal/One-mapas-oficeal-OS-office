package app.termuxconsole;

import android.content.*;
import android.os.Bundle;
import java.util.Map;
import java.util.concurrent.*;

/** Recebe o resultado que o Termux devolve e entrega a quem está esperando. */
public class ResultReceiver extends BroadcastReceiver {
  static final Map<String, BlockingQueue<Bundle>> Q = new ConcurrentHashMap<>();

  @Override public void onReceive(Context c, Intent i) {
    BlockingQueue<Bundle> q = Q.remove(i.getStringExtra("id"));
    Bundle b = i.getBundleExtra("result");
    if (q != null) q.add(b == null ? new Bundle() : b);
  }
}

package com.lnmusic.app;

import android.view.Window;
import android.view.WindowManager;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * LnSecure: menyalakan / mematikan FLAG_SECURE pada jendela app.
 * Saat menyala: screenshot dan rekam layar diblokir (hasilnya hitam / ditolak sistem),
 * dan pratinjau di daftar "recent apps" juga disembunyikan.
 * Dipakai chat.html hanya selama foto "sekali lihat" sedang terbuka.
 */
@CapacitorPlugin(name = "LnSecure")
public class LnSecurePlugin extends Plugin {

  @PluginMethod
  public void setSecure(final PluginCall call) {
    final boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
    if (getActivity() == null) { call.resolve(); return; }
    getActivity().runOnUiThread(new Runnable() {
      @Override public void run() {
        try {
          Window w = getActivity().getWindow();
          if (on) w.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
          else w.clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        } catch (Throwable e) { /* abaikan */ }
        JSObject r = new JSObject();
        r.put("on", on);
        call.resolve(r);
      }
    });
  }

  /** Jaring pengaman: kalau app ke background / ditutup saat foto terbuka, flag dilepas lagi di onDestroy. */
  @Override
  protected void handleOnDestroy() {
    try { getActivity().getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE); } catch (Throwable e) {}
    super.handleOnDestroy();
  }
}

package com.lnmusic.app;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import org.json.JSONException;

/**
 * Jembatan antara login native (LoginActivity) dan web (ln-auth.js).
 *  - getSession(): web mengambil sesi Supabase yang disimpan login native, lalu menaruhnya di localStorage
 *    (kunci sb-<ref>-auth-token) supaya LNChat dan semua fitur web langsung terbaca masuk.
 *  - logout(): hapus sesi native dan kembali ke layar login native.
 */
@CapacitorPlugin(name = "NativeAuth")
public class NativeAuthPlugin extends Plugin {
  private static final String PREF = "ln_native_auth";

  private static SharedPreferences sp(Context c) { return c.getSharedPreferences(PREF, Context.MODE_PRIVATE); }

  public static boolean hasSession(Context c) {
    String s = sp(c).getString("session", null);
    return s != null && s.length() > 20;
  }

  public static void save(Context c, String url, String key, String sessionJson) {
    sp(c).edit().putString("cfg_url", url).putString("cfg_key", key).putString("session", sessionJson).apply();
  }

  /** Dipanggil LoginActivity setelah login/daftar berhasil: web membuka tab Chat sekali, lalu penanda dihapus. */
  public static void markFresh(Context c) { markFresh(c, null); }

  /** greet = "Welcome back\nNama" (kepala + nama dipisah baris baru); ditampilkan lagi oleh penutup web sampai Chat siap. */
  public static void markFresh(Context c, String greet) {
    SharedPreferences.Editor e = sp(c).edit().putBoolean("fresh", true);
    if (greet != null && !greet.isEmpty()) e.putString("greet", greet); else e.remove("greet");
    e.apply();
  }

  public static void saveCfg(Context c, String url, String key) {
    sp(c).edit().putString("cfg_url", url).putString("cfg_key", key).apply();
  }

  /** @return {url, key} atau null kalau belum pernah tersimpan */
  public static String[] loadCfg(Context c) {
    String u = sp(c).getString("cfg_url", null), k = sp(c).getString("cfg_key", null);
    return (u != null && k != null) ? new String[] { u, k } : null;
  }

  public static void clear(Context c) { sp(c).edit().remove("session").remove("fresh").remove("greet").apply(); }

  /** Jembatan sinkron untuk web: LnFresh.take() -> true sekali sesudah login/daftar (dibaca sebelum halaman digambar). */
  @Override
  public void load() {
    try {
      final Context c = getContext();
      getBridge().getWebView().addJavascriptInterface(new Object() {
        @android.webkit.JavascriptInterface
        public boolean take() {
          SharedPreferences p = sp(c);
          boolean f = p.getBoolean("fresh", false);
          if (f) p.edit().remove("fresh").apply();
          return f;
        }
        /** Sapaan sekali pakai untuk penutup web (kosong kalau tidak ada). */
        @android.webkit.JavascriptInterface
        public String greet() {
          SharedPreferences p = sp(c);
          String g = p.getString("greet", "");
          if (g != null && !g.isEmpty()) p.edit().remove("greet").apply();
          return g == null ? "" : g;
        }
      }, "LnFresh");
    } catch (Exception e) { /* tanpa jembatan: jalur async getSession() tetap dipakai */ }
  }

  @PluginMethod
  public void getSession(PluginCall call) {
    JSObject r = new JSObject();
    try {
      String s = sp(getContext()).getString("session", null);
      String[] cfg = loadCfg(getContext());
      if (s != null && cfg != null) {
        r.put("session", new JSObject(s));
        JSObject c = new JSObject();
        c.put("url", cfg[0]);
        c.put("key", cfg[1]);
        r.put("cfg", c);
        if (sp(getContext()).getBoolean("fresh", false)) {
          r.put("fresh", true);
          sp(getContext()).edit().remove("fresh").apply();
        }
      }
    } catch (JSONException e) { /* kembalikan objek kosong: web yang memutuskan */ }
    call.resolve(r);
  }

  @PluginMethod
  public void logout(final PluginCall call) {
    clear(getContext());
    final Intent i = new Intent(getContext(), LoginActivity.class);
    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
    i.putExtra(LoginActivity.EXTRA_LOGGED_OUT, true);
    getActivity().runOnUiThread(new Runnable() {
      @Override public void run() {
        getContext().startActivity(i);
        getActivity().finish();
      }
    });
    call.resolve();
  }
}

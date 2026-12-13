package com.lnmusic.app;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.os.Build;
import androidx.core.app.NotificationCompat;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Outline;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;
import org.webrtc.AudioSource;
import org.webrtc.AudioTrack;
import org.webrtc.Camera1Enumerator;
import org.webrtc.Camera2Enumerator;
import org.webrtc.CameraEnumerator;
import org.webrtc.CameraVideoCapturer;
import org.webrtc.DataChannel;
import org.webrtc.DefaultVideoDecoderFactory;
import org.webrtc.DefaultVideoEncoderFactory;
import org.webrtc.EglBase;
import org.webrtc.IceCandidate;
import org.webrtc.MediaConstraints;
import org.webrtc.MediaStream;
import org.webrtc.MediaStreamTrack;
import org.webrtc.PeerConnection;
import org.webrtc.PeerConnectionFactory;
import org.webrtc.RTCStats;
import org.webrtc.RTCStatsCollectorCallback;
import org.webrtc.RTCStatsReport;
import org.webrtc.RendererCommon;
import org.webrtc.RtpReceiver;
import org.webrtc.RtpTransceiver;
import org.webrtc.SdpObserver;
import org.webrtc.SessionDescription;
import org.webrtc.SurfaceTextureHelper;
import org.webrtc.SurfaceViewRenderer;
import org.webrtc.VideoCapturer;
import org.webrtc.VideoSource;
import org.webrtc.VideoTrack;
import org.webrtc.audio.JavaAudioDeviceModule;

/**
 * LnVideo: video call 1:1 native (WebRTC + kamera Camera2 + layar panggilan native).
 * Sinyal (offer/answer/ICE, 'cam', 'mute') tetap lewat Supabase di chat.html; plugin ini memegang
 * PeerConnection, mikrofon, kamera, dan menggambar layar video call di atas WebView.
 * Video call grup (id 'vcg') tidak lewat sini. Kalau prepare() mengembalikan ok=false,
 * chat.html otomatis memakai jalur WebView lama.
 */
@CapacitorPlugin(name = "LnVideo")
public class LnVideoPlugin extends Plugin {
  private static boolean inited = false;
  private final Object lock = new Object();
  private final Handler ui = new Handler(Looper.getMainLooper());
  private volatile int gen = 0;
  private volatile boolean muted = false, camOff = false, capturing = false, front = true;

  private EglBase egl;
  private PeerConnectionFactory factory;
  private JavaAudioDeviceModule adm;
  private PeerConnection pc;
  private AudioSource aSrc;
  private AudioTrack aTrack;
  private VideoSource vSrc;
  private VideoTrack vTrack, rTrack;
  private VideoCapturer capturer;
  private SurfaceTextureHelper sth;

  // ---- UI (hanya disentuh di main thread) ----
  private FrameLayout root;
  private SurfaceViewRenderer remoteR, localR;
  private TextView tvName, tvSub, tvChip, bMic, bCam, bFlip, bSpk, bEnd;
  private LinearLayout header, bar;
  private boolean remoteShown = false, uiMuted = false, uiCamOff = false, uiPeerOff = false, uiPm = false, uiSpk = false, uiEnded = false;
  private long uiT0 = 0;
  private String uiNm = "", uiSub = "";
  private final Runnable tick = new Runnable() {
    public void run() {
      if (root == null) return;
      applyUi();
      ui.postDelayed(this, 1000);
    }
  };

  private static synchronized void ensureInit(Context ctx) {
    if (inited) return;
    PeerConnectionFactory.initialize(
        PeerConnectionFactory.InitializationOptions.builder(ctx.getApplicationContext()).createInitializationOptions());
    inited = true;
  }

  private boolean denied(String perm) {
    return ContextCompat.checkSelfPermission(getContext(), perm) != PackageManager.PERMISSION_GRANTED;
  }

  private int dp(int v) {
    return (int) (v * getContext().getResources().getDisplayMetrics().density + 0.5f);
  }

  private VideoCapturer makeCapturer(Context ctx, boolean wantFront) {
    CameraEnumerator en = Camera2Enumerator.isSupported(ctx) ? new Camera2Enumerator(ctx) : new Camera1Enumerator(true);
    for (String n : en.getDeviceNames()) {
      if (en.isFrontFacing(n) == wantFront) {
        VideoCapturer c = en.createCapturer(n, null);
        if (c != null) return c;
      }
    }
    for (String n : en.getDeviceNames()) {
      VideoCapturer c = en.createCapturer(n, null);
      if (c != null) return c;
    }
    return null;
  }

  /**
   * Cek izin, nyalakan kamera + mikrofon, tampilkan layar video call native.
   * ok=false -> chat.html jatuh kembali ke video call WebView.
   */
  @PluginMethod
  public void prepare(final PluginCall call) {
    final JSObject r = new JSObject();
    try {
      if (denied(Manifest.permission.RECORD_AUDIO) || denied(Manifest.permission.CAMERA) || getActivity() == null) {
        r.put("ok", false);
        r.put("why", "perm");
        call.resolve(r);
        return;
      }
      closeInternal();
      ui.post(new Runnable() { public void run() { removeOverlayNow(); } });
      Context ctx = getContext().getApplicationContext();
      ensureInit(ctx);
      muted = false; camOff = false; front = true;
      egl = EglBase.create();
      adm = JavaAudioDeviceModule.builder(ctx)
          .setUseHardwareAcousticEchoCanceler(true)
          .setUseHardwareNoiseSuppressor(true)
          .createAudioDeviceModule();
      factory = PeerConnectionFactory.builder()
          .setAudioDeviceModule(adm)
          .setVideoEncoderFactory(new DefaultVideoEncoderFactory(egl.getEglBaseContext(), true, true))
          .setVideoDecoderFactory(new DefaultVideoDecoderFactory(egl.getEglBaseContext()))
          .createPeerConnectionFactory();
      aSrc = factory.createAudioSource(new MediaConstraints());
      aTrack = factory.createAudioTrack("ln-a0", aSrc);
      vSrc = factory.createVideoSource(false);
      capturer = makeCapturer(ctx, true);
      if (capturer == null) throw new RuntimeException("no camera");
      sth = SurfaceTextureHelper.create("ln-cap", egl.getEglBaseContext());
      capturer.initialize(sth, ctx, vSrc.getCapturerObserver());
      capturer.startCapture(960, 720, 30);
      capturing = true;
      vTrack = factory.createVideoTrack("ln-v0", vSrc);
      final String name = call.getString("name", "");
      getActivity().runOnUiThread(new Runnable() {
        public void run() {
          try {
            buildUi(name);
            r.put("ok", true);
          } catch (Throwable t) {
            closeInternal();
            r.put("ok", false);
            r.put("why", String.valueOf(t));
          }
          call.resolve(r);
        }
      });
    } catch (Throwable t) {
      closeInternal();
      r.put("ok", false);
      r.put("why", String.valueOf(t));
      call.resolve(r);
    }
  }

  @PluginMethod
  public void create(final PluginCall call) {
    try {
      if (factory == null || aTrack == null || vTrack == null) throw new RuntimeException("not prepared");
      int g;
      synchronized (lock) { g = ++gen; }
      PeerConnection old = pc;
      pc = null;
      if (old != null) { try { old.close(); old.dispose(); } catch (Throwable e) { } }
      List<PeerConnection.IceServer> servers = parseIce(call.getArray("ice"));
      PeerConnection.RTCConfiguration cfg = new PeerConnection.RTCConfiguration(servers);
      cfg.sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN;
      cfg.bundlePolicy = PeerConnection.BundlePolicy.MAXBUNDLE;
      cfg.continualGatheringPolicy = PeerConnection.ContinualGatheringPolicy.GATHER_CONTINUALLY;
      cfg.iceCandidatePoolSize = 2;
      pc = factory.createPeerConnection(cfg, new Obs(g));
      if (pc == null) throw new RuntimeException("createPeerConnection null");
      aTrack.setEnabled(!muted);
      vTrack.setEnabled(!camOff);
      pc.addTrack(aTrack, Collections.singletonList("ln-s0"));
      pc.addTrack(vTrack, Collections.singletonList("ln-s0"));
      call.resolve();
    } catch (Throwable t) {
      call.reject("create: " + t);
    }
  }

  private List<PeerConnection.IceServer> parseIce(JSArray arr) {
    List<PeerConnection.IceServer> out = new ArrayList<>();
    try {
      if (arr != null) {
        for (int i = 0; i < arr.length(); i++) {
          JSONObject o = arr.getJSONObject(i);
          List<String> urls = new ArrayList<>();
          Object u = o.opt("urls");
          if (u == null) u = o.opt("url");
          if (u instanceof JSONArray) {
            JSONArray ua = (JSONArray) u;
            for (int k = 0; k < ua.length(); k++) urls.add(ua.getString(k));
          } else if (u != null) {
            urls.add(String.valueOf(u));
          }
          if (urls.isEmpty()) continue;
          PeerConnection.IceServer.Builder b = PeerConnection.IceServer.builder(urls);
          String un = o.optString("username", "");
          String cr = o.optString("credential", "");
          if (!un.isEmpty()) b.setUsername(un);
          if (!cr.isEmpty()) b.setPassword(cr);
          out.add(b.createIceServer());
        }
      }
    } catch (Throwable t) { /* pakai STUN cadangan */ }
    if (out.isEmpty()) {
      out.add(PeerConnection.IceServer.builder("stun:stun.l.google.com:19302").createIceServer());
    }
    return out;
  }

  @PluginMethod
  public void createOffer(PluginCall call) {
    Boolean rs = call.getBoolean("iceRestart", false);
    createSdp(call, true, Boolean.TRUE.equals(rs));
  }

  @PluginMethod
  public void createAnswer(PluginCall call) {
    createSdp(call, false, false);
  }

  private void createSdp(final PluginCall call, boolean offer, boolean restart) {
    PeerConnection p = pc;
    if (p == null) { call.reject("no pc"); return; }
    MediaConstraints mc = new MediaConstraints();
    mc.mandatory.add(new MediaConstraints.KeyValuePair("OfferToReceiveAudio", "true"));
    mc.mandatory.add(new MediaConstraints.KeyValuePair("OfferToReceiveVideo", "true"));
    if (restart) mc.mandatory.add(new MediaConstraints.KeyValuePair("IceRestart", "true"));
    SdpObserver so = new SdpObs() {
      @Override public void onCreateSuccess(SessionDescription d) {
        JSObject r = new JSObject();
        r.put("type", d.type.canonicalForm());
        r.put("sdp", d.description);
        call.resolve(r);
      }
      @Override public void onCreateFailure(String e) { call.reject("sdp: " + e); }
    };
    if (offer) p.createOffer(so, mc); else p.createAnswer(so, mc);
  }

  @PluginMethod
  public void setLocal(PluginCall call) { setDesc(call, true); }

  @PluginMethod
  public void setRemote(PluginCall call) { setDesc(call, false); }

  private void setDesc(final PluginCall call, boolean local) {
    PeerConnection p = pc;
    if (p == null) { call.reject("no pc"); return; }
    String type = call.getString("type");
    String sdp = call.getString("sdp");
    if (type == null || sdp == null) { call.reject("bad sdp"); return; }
    SessionDescription d = new SessionDescription(SessionDescription.Type.fromCanonicalForm(type), sdp);
    SdpObserver so = new SdpObs() {
      @Override public void onSetSuccess() { call.resolve(); }
      @Override public void onSetFailure(String e) { call.reject("set: " + e); }
    };
    if (local) p.setLocalDescription(so, d); else p.setRemoteDescription(so, d);
  }

  @PluginMethod
  public void addIce(PluginCall call) {
    PeerConnection p = pc;
    String c = call.getString("candidate");
    if (p == null || c == null || c.isEmpty()) { call.resolve(); return; }
    String mid = call.getString("sdpMid", "");
    Integer idx = call.getInt("sdpMLineIndex", 0);
    int i = (idx == null || idx < 0) ? 0 : idx;
    try { p.addIceCandidate(new IceCandidate(mid == null ? "" : mid, i, c)); } catch (Throwable t) { /* abaikan */ }
    call.resolve();
  }

  // ---------- kontrol dari JS (sumber kebenaran: state di chat.html) ----------

  @PluginMethod
  public void setMute(PluginCall call) {
    muted = Boolean.TRUE.equals(call.getBoolean("on", false));
    AudioTrack t = aTrack;
    if (t != null) { try { t.setEnabled(!muted); } catch (Throwable e) { /* abaikan */ } }
    call.resolve();
  }

  /** Kamera mati = capture dihentikan (lampu kamera padam, hemat baterai, aman saat app di latar). */
  @PluginMethod
  public void setCam(PluginCall call) {
    boolean off = Boolean.TRUE.equals(call.getBoolean("off", false));
    if (off != camOff) {
      camOff = off;
      VideoTrack t = vTrack;
      VideoCapturer c = capturer;
      try {
        if (t != null) t.setEnabled(!off);
        if (c != null) {
          if (off && capturing) { c.stopCapture(); capturing = false; }
          else if (!off && !capturing) { c.startCapture(960, 720, 30); capturing = true; }
        }
      } catch (Throwable e) { /* abaikan */ }
    }
    call.resolve();
  }

  @PluginMethod
  public void flip(final PluginCall call) {
    VideoCapturer c = capturer;
    if (!(c instanceof CameraVideoCapturer) || camOff || !capturing) { call.reject("no camera"); return; }
    ((CameraVideoCapturer) c).switchCamera(new CameraVideoCapturer.CameraSwitchHandler() {
      public void onCameraSwitchDone(boolean isFront) {
        front = isFront;
        ui.post(new Runnable() { public void run() { applyUi(); } });
        JSObject r = new JSObject();
        r.put("face", isFront ? "user" : "environment");
        call.resolve(r);
      }
      public void onCameraSwitchError(String e) { call.reject(String.valueOf(e)); }
    });
  }

  /** Perbarui teks/tombol layar native. Dipanggil chat.html tiap clPaint(). */
  @PluginMethod
  public void update(final PluginCall call) {
    final JSObject d = call.getData();
    ui.post(new Runnable() {
      public void run() {
        uiNm = d.optString("nm", "");
        uiSub = d.optString("sub", "");
        uiT0 = d.optLong("t0", 0);
        uiMuted = d.optBoolean("muted", false);
        uiCamOff = d.optBoolean("camOff", false);
        uiPeerOff = d.optBoolean("peerOff", false);
        uiPm = d.optBoolean("pm", false);
        uiSpk = d.optBoolean("spk", false);
        applyUi();
      }
    });
    call.resolve();
  }

  /** Panggilan selesai: lepas kamera/koneksi, tampilkan teks penutup sebentar, lalu tutup layar. */
  @PluginMethod
  public void end(PluginCall call) {
    final String text = call.getString("text", "Panggilan berakhir");
    closeInternal();
    ui.post(new Runnable() {
      public void run() {
        uiEnded = true;
        uiSub = text;
        uiT0 = 0;
        applyUi();
        ui.removeCallbacks(removeRunnable);
        ui.postDelayed(removeRunnable, 1300);
      }
    });
    call.resolve();
  }

  @PluginMethod
  public void close(PluginCall call) {
    closeInternal();
    ui.post(new Runnable() {
      public void run() {
        ui.removeCallbacks(removeRunnable);
        ui.postDelayed(removeRunnable, 3000);   // cadangan bila end() tidak datang
      }
    });
    call.resolve();
  }

  private static double num(Object o) {
    return (o instanceof Number) ? ((Number) o).doubleValue() : 0;
  }

  @PluginMethod
  public void getStats(final PluginCall call) {
    PeerConnection p = pc;
    if (p == null) {
      JSObject r = new JSObject();
      r.put("stats", new JSArray());
      call.resolve(r);
      return;
    }
    p.getStats(new RTCStatsCollectorCallback() {
      @Override public void onStatsDelivered(RTCStatsReport rep) {
        JSArray out = new JSArray();
        try {
          for (RTCStats s : rep.getStatsMap().values()) {
            String t = s.getType();
            Map<String, Object> m = s.getMembers();
            if ("candidate-pair".equals(t)) {
              JSObject o = new JSObject();
              o.put("type", t);
              o.put("nominated", Boolean.TRUE.equals(m.get("nominated")));
              o.put("state", String.valueOf(m.get("state")));
              o.put("currentRoundTripTime", num(m.get("currentRoundTripTime")));
              out.put(o);
            } else if ("inbound-rtp".equals(t)) {
              JSObject o = new JSObject();
              o.put("type", t);
              o.put("kind", String.valueOf(m.get("kind")));
              o.put("packetsLost", num(m.get("packetsLost")));
              o.put("packetsReceived", num(m.get("packetsReceived")));
              out.put(o);
            }
          }
        } catch (Throwable e) { /* kirim apa adanya */ }
        JSObject r = new JSObject();
        r.put("stats", out);
        call.resolve(r);
      }
    });
  }

  @Override
  protected void handleOnDestroy() {
    closeInternal();
    ui.post(new Runnable() { public void run() { removeOverlayNow(); } });
    super.handleOnDestroy();
  }

  // ---------- notifikasi ajakan video call (muncul di atas layar walau app di latar) ----------

  private static final String VCH = "lnmusic_vcreq_v1";
  private static final int VID = 7020;

  @PluginMethod
  public void reqNotify(PluginCall call) {
    try {
      Context c = getContext().getApplicationContext();
      NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
      if (nm != null) {
        if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel(VCH) == null) {
          NotificationChannel ch = new NotificationChannel(VCH, "Ajakan video call", NotificationManager.IMPORTANCE_HIGH);
          ch.enableVibration(true);
          nm.createNotificationChannel(ch);
        }
        int icon = c.getResources().getIdentifier("ln_stat_call", "drawable", c.getPackageName());
        if (icon == 0) icon = android.R.drawable.sym_action_call;
        int imm = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
        Intent open = new Intent(c, MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(c, 7021, open, imm | PendingIntent.FLAG_UPDATE_CURRENT);
        String name = call.getString("name", "Teman");
        Notification n = new NotificationCompat.Builder(c, VCH)
            .setSmallIcon(icon).setContentTitle(name).setContentText("Mengajak beralih ke video call")
            .setPriority(NotificationCompat.PRIORITY_HIGH).setCategory(NotificationCompat.CATEGORY_CALL)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE).setAutoCancel(true).setTimeoutAfter(30000)
            .setContentIntent(pi).build();
        nm.notify(VID, n);
      }
    } catch (Throwable t) { /* tanpa izin notifikasi: abaikan, kartu di layar tetap muncul */ }
    call.resolve();
  }

  @PluginMethod
  public void reqCancel(PluginCall call) {
    try {
      NotificationManager nm = (NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
      if (nm != null) nm.cancel(VID);
    } catch (Throwable t) { }
    call.resolve();
  }

  // ---------- pelepasan sumber daya ----------

  private void closeInternal() {
    PeerConnection p; AudioTrack at; AudioSource as; VideoTrack vt, rt; VideoSource vs; VideoCapturer cap;
    SurfaceTextureHelper st; PeerConnectionFactory f; JavaAudioDeviceModule a; EglBase e;
    final SurfaceViewRenderer rr, lr;
    boolean cp;
    synchronized (lock) {
      gen++;
      p = pc; at = aTrack; as = aSrc; vt = vTrack; rt = rTrack; vs = vSrc; cap = capturer; st = sth; f = factory; a = adm; e = egl;
      rr = remoteR; lr = localR; cp = capturing;
      pc = null; aTrack = null; aSrc = null; vTrack = null; rTrack = null; vSrc = null; capturer = null; sth = null;
      factory = null; adm = null; egl = null; capturing = false;
    }
    try { if (rt != null && rr != null) rt.removeSink(rr); } catch (Throwable x) { }
    try { if (vt != null && lr != null) vt.removeSink(lr); } catch (Throwable x) { }
    try { if (cap != null && cp) cap.stopCapture(); } catch (Throwable x) { }
    try { if (cap != null) cap.dispose(); } catch (Throwable x) { }
    try { if (st != null) st.dispose(); } catch (Throwable x) { }
    try { if (p != null) p.close(); } catch (Throwable x) { }
    try { if (p != null) p.dispose(); } catch (Throwable x) { }
    try { if (vt != null) vt.dispose(); } catch (Throwable x) { }
    try { if (vs != null) vs.dispose(); } catch (Throwable x) { }
    try { if (at != null) at.dispose(); } catch (Throwable x) { }
    try { if (as != null) as.dispose(); } catch (Throwable x) { }
    try { if (f != null) f.dispose(); } catch (Throwable x) { }
    try { if (a != null) a.release(); } catch (Throwable x) { }
    final EglBase eg = e;
    ui.post(new Runnable() {
      public void run() {
        try { if (rr != null) rr.release(); } catch (Throwable x) { }
        try { if (lr != null) lr.release(); } catch (Throwable x) { }
        try { if (eg != null) eg.release(); } catch (Throwable x) { }
        if (rr != null && rr.getParent() != null) { try { ((ViewGroup) rr.getParent()).removeView(rr); } catch (Throwable x) { } }
        if (lr != null && lr.getParent() != null) { try { ((ViewGroup) lr.getParent()).removeView(lr); } catch (Throwable x) { } }
        if (remoteR == rr) remoteR = null;
        if (localR == lr) localR = null;
      }
    });
  }

  private final Runnable removeRunnable = new Runnable() {
    public void run() { removeOverlayNow(); }
  };

  private void removeOverlayNow() {
    ui.removeCallbacks(tick);
    ui.removeCallbacks(removeRunnable);
    if (root != null && root.getParent() != null) {
      try { ((ViewGroup) root.getParent()).removeView(root); } catch (Throwable x) { }
    }
    root = null;
    uiEnded = false;
  }

  // ---------- layar video call native ----------

  private TextView circle(String label, final String act) {
    TextView t = new TextView(getContext());
    t.setText(label);
    t.setTextSize(22);
    t.setGravity(Gravity.CENTER);
    t.setTextColor(Color.WHITE);
    LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(56), dp(56));
    lp.setMargins(dp(7), 0, dp(7), 0);
    t.setLayoutParams(lp);
    t.setOnClickListener(new View.OnClickListener() {
      public void onClick(View v) {
        if (uiEnded) return;
        JSObject o = new JSObject();
        o.put("a", act);
        try { notifyListeners("vvact", o); } catch (Throwable e) { }
      }
    });
    return t;
  }

  private void paintCircle(TextView t, int color) {
    GradientDrawable g = new GradientDrawable();
    g.setShape(GradientDrawable.OVAL);
    g.setColor(color);
    t.setBackground(g);
  }

  private void buildUi(String name) {
    Context c = getContext();
    ViewGroup content = (ViewGroup) getActivity().findViewById(android.R.id.content);
    root = new FrameLayout(c);
    root.setBackgroundColor(Color.parseColor("#07100c"));
    root.setClickable(true);
    root.setKeepScreenOn(true);
    root.setFocusableInTouchMode(true);
    root.setOnKeyListener(new View.OnKeyListener() {
      public boolean onKey(View v, int code, KeyEvent e) { return code == KeyEvent.KEYCODE_BACK; }   // back tidak menutup panggilan
    });

    remoteShown = false; uiEnded = false; uiMuted = false; uiCamOff = false; uiPeerOff = false; uiPm = false; uiT0 = 0;
    uiNm = name == null ? "" : name;
    uiSub = "Menyambungkan…";

    remoteR = new SurfaceViewRenderer(c);
    remoteR.init(egl.getEglBaseContext(), new RendererCommon.RendererEvents() {
      public void onFirstFrameRendered() {
        ui.post(new Runnable() { public void run() { remoteShown = true; applyUi(); } });
      }
      public void onFrameResolutionChanged(int w, int h, int rot) { }
    });
    remoteR.setScalingType(RendererCommon.ScalingType.SCALE_ASPECT_FILL);
    remoteR.setEnableHardwareScaler(true);
    root.addView(remoteR, new FrameLayout.LayoutParams(-1, -1));

    localR = new SurfaceViewRenderer(c);
    localR.init(egl.getEglBaseContext(), null);
    localR.setScalingType(RendererCommon.ScalingType.SCALE_ASPECT_FILL);
    localR.setEnableHardwareScaler(true);
    localR.setZOrderMediaOverlay(true);
    localR.setMirror(true);
    localR.setOutlineProvider(new ViewOutlineProvider() {
      public void getOutline(View v, Outline o) { o.setRoundRect(0, 0, v.getWidth(), v.getHeight(), dp(16)); }
    });
    root.addView(localR, new FrameLayout.LayoutParams(-1, -1));
    if (vTrack != null) vTrack.addSink(localR);

    tvChip = new TextView(c);
    tvChip.setTextColor(Color.WHITE);
    tvChip.setTextSize(15);
    tvChip.setGravity(Gravity.CENTER);
    tvChip.setPadding(dp(18), dp(11), dp(18), dp(11));
    GradientDrawable chipBg = new GradientDrawable();
    chipBg.setCornerRadius(dp(30));
    chipBg.setColor(Color.parseColor("#99000000"));
    tvChip.setBackground(chipBg);
    FrameLayout.LayoutParams clp = new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER);
    clp.leftMargin = clp.rightMargin = dp(24);
    root.addView(tvChip, clp);

    header = new LinearLayout(c);
    header.setOrientation(LinearLayout.VERTICAL);
    header.setGravity(Gravity.CENTER_HORIZONTAL);
    header.setPadding(dp(16), dp(40), dp(16), dp(28));
    GradientDrawable scrim = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[] {0xA6000000, 0x00000000});
    header.setBackground(scrim);
    tvName = new TextView(c);
    tvName.setTextColor(Color.WHITE);
    tvName.setTextSize(19);
    tvName.setSingleLine(true);
    tvName.setGravity(Gravity.CENTER);
    tvSub = new TextView(c);
    tvSub.setTextColor(0xCCFFFFFF);
    tvSub.setTextSize(13);
    tvSub.setGravity(Gravity.CENTER);
    header.addView(tvName, new LinearLayout.LayoutParams(-1, -2));
    header.addView(tvSub, new LinearLayout.LayoutParams(-1, -2));
    root.addView(header, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));

    bar = new LinearLayout(c);
    bar.setOrientation(LinearLayout.HORIZONTAL);
    bar.setGravity(Gravity.CENTER);
    bMic = circle("🎤", "mic");
    bCam = circle("📷", "cam");
    bFlip = circle("🔄", "flip");
    bSpk = circle("🔈", "spk");
    bEnd = circle("📞", "end");
    bar.addView(bMic); bar.addView(bCam); bar.addView(bFlip); bar.addView(bSpk); bar.addView(bEnd);
    FrameLayout.LayoutParams blp = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
    blp.bottomMargin = dp(40);
    root.addView(bar, blp);

    root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
      public android.view.WindowInsets onApplyWindowInsets(View v, android.view.WindowInsets ins) {
        header.setPadding(dp(16), ins.getSystemWindowInsetTop() + dp(12), dp(16), dp(28));
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) bar.getLayoutParams();
        lp.bottomMargin = ins.getSystemWindowInsetBottom() + dp(24);
        bar.setLayoutParams(lp);
        return ins;
      }
    });

    root.setAlpha(0f);
    content.addView(root, new FrameLayout.LayoutParams(-1, -1));
    root.animate().alpha(1f).setDuration(280).start();   // peralihan halus dari layar telepon suara
    root.requestApplyInsets();
    root.requestFocus();
    applyUi();
    ui.removeCallbacks(tick);
    ui.postDelayed(tick, 1000);
  }

  private static String fmt(long ms) {
    long s = Math.max(0, ms / 1000);
    long h = s / 3600, m = (s % 3600) / 60, ss = s % 60;
    return h > 0 ? String.format(Locale.US, "%d:%02d:%02d", h, m, ss) : String.format(Locale.US, "%02d:%02d", m, ss);
  }

  private void applyUi() {
    if (root == null) return;
    tvName.setText(uiNm);
    tvSub.setText(uiT0 > 0 ? fmt(System.currentTimeMillis() - uiT0) : uiSub);
    boolean big = !remoteShown;   // sebelum lawan tampil: kamera sendiri memenuhi layar
    if (localR != null) {
      FrameLayout.LayoutParams lp;
      if (big) {
        lp = new FrameLayout.LayoutParams(-1, -1);
        localR.setClipToOutline(false);
      } else {
        lp = new FrameLayout.LayoutParams(dp(110), dp(150), Gravity.TOP | Gravity.END);
        lp.topMargin = dp(96);
        lp.rightMargin = dp(14);
        localR.setClipToOutline(true);
      }
      if (localR.getLayoutParams() == null || ((FrameLayout.LayoutParams) localR.getLayoutParams()).width != lp.width) {
        localR.setLayoutParams(lp);
      }
      localR.setMirror(front);
      localR.setVisibility(uiCamOff ? View.INVISIBLE : View.VISIBLE);
    }
    // remote harus tetap VISIBLE sebelum frame pertama (SurfaceView yang disembunyikan tidak menggambar apa pun)
    if (remoteR != null) remoteR.setVisibility(remoteShown && uiPeerOff ? View.INVISIBLE : View.VISIBLE);
    String chip = "";
    if (uiEnded) chip = "";
    else if (uiPeerOff && remoteShown) chip = uiNm + " mematikan kamera";
    else if (uiCamOff && big) chip = "Kamera kamu mati";
    else if (uiPm && remoteShown) chip = uiNm + " mematikan mikrofon";
    tvChip.setText(chip);
    tvChip.setVisibility(chip.length() > 0 ? View.VISIBLE : View.GONE);
    bar.setVisibility(uiEnded ? View.INVISIBLE : View.VISIBLE);
    paintCircle(bMic, uiMuted ? 0xFFFFFFFF : 0x44FFFFFF);
    bMic.setText(uiMuted ? "🔇" : "🎤");
    paintCircle(bCam, uiCamOff ? 0xFFFFFFFF : 0x44FFFFFF);
    bCam.setText(uiCamOff ? "🚫" : "📷");
    paintCircle(bFlip, 0x44FFFFFF);
    paintCircle(bSpk, uiSpk ? 0xFFFFFFFF : 0x44FFFFFF);
    bSpk.setText(uiSpk ? "🔊" : "🔈");
    paintCircle(bEnd, 0xFFEF4444);
  }

  private void attachRemote(VideoTrack vt) {
    if (vt == null || vt == rTrack) return;
    rTrack = vt;
    try { vt.setEnabled(true); } catch (Throwable e) { }
    final VideoTrack t = vt;
    ui.post(new Runnable() {
      public void run() {
        if (remoteR != null && rTrack == t) { try { t.addSink(remoteR); } catch (Throwable e) { } }
      }
    });
  }

  private void emit(String ev, JSObject d) {
    try { notifyListeners(ev, d); } catch (Throwable e) { }
  }

  private static class SdpObs implements SdpObserver {
    public void onCreateSuccess(SessionDescription d) { }
    public void onSetSuccess() { }
    public void onCreateFailure(String e) { }
    public void onSetFailure(String e) { }
  }

  /** Observer tanpa @Override: aman walau versi library menandai sebagian method sebagai default. */
  private class Obs implements PeerConnection.Observer {
    private final int g;
    Obs(int g) { this.g = g; }
    private boolean live() { return g == gen; }

    public void onIceCandidate(IceCandidate c) {
      if (!live() || c == null) return;
      JSObject o = new JSObject();
      o.put("candidate", c.sdp);
      o.put("sdpMid", c.sdpMid);
      o.put("sdpMLineIndex", c.sdpMLineIndex);
      emit("vvice", o);
    }
    public void onConnectionChange(PeerConnection.PeerConnectionState s) {
      if (!live() || s == null) return;
      if (s == PeerConnection.PeerConnectionState.CONNECTED) {
        try { PeerConnection p = pc; if (p != null) p.setBitrate(300000, 1500000, 2500000); } catch (Throwable e) { }
      }
      JSObject o = new JSObject();
      o.put("state", s.name().toLowerCase(Locale.ROOT));
      emit("vvstate", o);
    }
    public void onTrack(RtpTransceiver t) {
      if (!live() || t == null) return;
      try {
        MediaStreamTrack tr = t.getReceiver().track();
        if (tr instanceof VideoTrack) attachRemote((VideoTrack) tr);
      } catch (Throwable e) { }
    }
    public void onAddTrack(RtpReceiver r, MediaStream[] s) {
      if (!live() || r == null) return;
      try {
        MediaStreamTrack tr = r.track();
        if (tr instanceof VideoTrack) attachRemote((VideoTrack) tr);
      } catch (Throwable e) { }
    }
    public void onSignalingChange(PeerConnection.SignalingState s) { }
    public void onIceConnectionChange(PeerConnection.IceConnectionState s) { }
    public void onStandardizedIceConnectionChange(PeerConnection.IceConnectionState s) { }
    public void onIceConnectionReceivingChange(boolean b) { }
    public void onIceGatheringChange(PeerConnection.IceGatheringState s) { }
    public void onIceCandidatesRemoved(IceCandidate[] c) { }
    public void onAddStream(MediaStream s) { }
    public void onRemoveStream(MediaStream s) { }
    public void onDataChannel(DataChannel d) { }
    public void onRenegotiationNeeded() { }
  }
}

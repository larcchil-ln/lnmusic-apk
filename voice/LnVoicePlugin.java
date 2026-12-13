package com.lnmusic.app;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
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
import org.webrtc.DataChannel;
import org.webrtc.IceCandidate;
import org.webrtc.MediaConstraints;
import org.webrtc.MediaStream;
import org.webrtc.PeerConnection;
import org.webrtc.PeerConnectionFactory;
import org.webrtc.RTCStats;
import org.webrtc.RTCStatsCollectorCallback;
import org.webrtc.RTCStatsReport;
import org.webrtc.RtpReceiver;
import org.webrtc.RtpTransceiver;
import org.webrtc.SdpObserver;
import org.webrtc.SessionDescription;
import org.webrtc.audio.JavaAudioDeviceModule;

/**
 * LnVoice: telepon SUARA 1:1 lewat WebRTC native (bukan WebView).
 * Sinyal (offer/answer/ICE) tetap lewat Supabase di chat.html; plugin ini hanya memegang
 * PeerConnection + mikrofon + pemutaran suara, jadi pemrosesan audio tidak membebani WebView.
 * Standar SDP/ICE sama, jadi tetap nyambung dengan lawan bicara yang memakai web / APK lama.
 * Pengalihan speaker / mode audio tetap diurus LnCallService (AudioManager), tidak diubah.
 */
@CapacitorPlugin(name = "LnVoice")
public class LnVoicePlugin extends Plugin {
  private static boolean inited = false;
  private final Object lock = new Object();
  private volatile int gen = 0;          // nomor panggilan; event dari panggilan lama diabaikan
  private volatile boolean muted = false;
  private PeerConnectionFactory factory;
  private JavaAudioDeviceModule adm;
  private PeerConnection pc;
  private AudioSource src;
  private AudioTrack track;

  private static synchronized void ensureInit(Context ctx) {
    if (inited) return;
    PeerConnectionFactory.initialize(
        PeerConnectionFactory.InitializationOptions.builder(ctx.getApplicationContext()).createInitializationOptions());
    inited = true;
  }

  /** Cek izin mikrofon + muat library native. ok=false -> chat.html jatuh kembali ke WebRTC WebView. */
  @PluginMethod
  public void prepare(PluginCall call) {
    JSObject r = new JSObject();
    try {
      Context ctx = getContext();
      if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
        r.put("ok", false);
        r.put("why", "perm");
        call.resolve(r);
        return;
      }
      ensureInit(ctx);
      muted = false;
      r.put("ok", true);
    } catch (Throwable t) {
      r.put("ok", false);
      r.put("why", String.valueOf(t));
    }
    call.resolve(r);
  }

  @PluginMethod
  public void create(final PluginCall call) {
    try {
      closeInternal();
      int g;
      synchronized (lock) { g = ++gen; }
      Context ctx = getContext().getApplicationContext();
      ensureInit(ctx);
      List<PeerConnection.IceServer> servers = parseIce(call.getArray("ice"));
      adm = JavaAudioDeviceModule.builder(ctx)
          .setUseHardwareAcousticEchoCanceler(true)
          .setUseHardwareNoiseSuppressor(true)
          .createAudioDeviceModule();
      factory = PeerConnectionFactory.builder().setAudioDeviceModule(adm).createPeerConnectionFactory();
      PeerConnection.RTCConfiguration cfg = new PeerConnection.RTCConfiguration(servers);
      cfg.sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN;
      cfg.bundlePolicy = PeerConnection.BundlePolicy.MAXBUNDLE;
      cfg.continualGatheringPolicy = PeerConnection.ContinualGatheringPolicy.GATHER_CONTINUALLY;
      cfg.iceCandidatePoolSize = 2;
      pc = factory.createPeerConnection(cfg, new Obs(g));
      if (pc == null) throw new RuntimeException("createPeerConnection null");
      src = factory.createAudioSource(new MediaConstraints());
      track = factory.createAudioTrack("ln-a0", src);
      track.setEnabled(!muted);
      pc.addTrack(track, Collections.singletonList("ln-s0"));
      call.resolve();
    } catch (Throwable t) {
      closeInternal();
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
    } catch (Throwable t) { /* pakai STUN cadangan di bawah */ }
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
    mc.mandatory.add(new MediaConstraints.KeyValuePair("OfferToReceiveVideo", "false"));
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

  @PluginMethod
  public void setMute(PluginCall call) {
    muted = Boolean.TRUE.equals(call.getBoolean("on", false));
    AudioTrack t = track;
    if (t != null) { try { t.setEnabled(!muted); } catch (Throwable e) { /* abaikan */ } }
    call.resolve();
  }

  private static double num(Object o) {
    return (o instanceof Number) ? ((Number) o).doubleValue() : 0;
  }

  /** Statistik ringkas untuk indikator "Sinyal lemah" (bentuknya meniru getStats() di browser). */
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

  @PluginMethod
  public void close(PluginCall call) {
    closeInternal();
    call.resolve();
  }

  @Override
  protected void handleOnDestroy() {
    closeInternal();
    super.handleOnDestroy();
  }

  private void closeInternal() {
    PeerConnection p; AudioTrack t; AudioSource s; PeerConnectionFactory f; JavaAudioDeviceModule a;
    synchronized (lock) {
      gen++;
      p = pc; t = track; s = src; f = factory; a = adm;
      pc = null; track = null; src = null; factory = null; adm = null;
    }
    try { if (p != null) p.close(); } catch (Throwable e) { }
    try { if (p != null) p.dispose(); } catch (Throwable e) { }
    try { if (t != null) t.dispose(); } catch (Throwable e) { }
    try { if (s != null) s.dispose(); } catch (Throwable e) { }
    try { if (f != null) f.dispose(); } catch (Throwable e) { }
    try { if (a != null) a.release(); } catch (Throwable e) { }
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
      emit("nvice", o);
    }
    public void onConnectionChange(PeerConnection.PeerConnectionState s) {
      if (!live() || s == null) return;
      JSObject o = new JSObject();
      o.put("state", s.name().toLowerCase(Locale.ROOT));
      emit("nvstate", o);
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
    public void onAddTrack(RtpReceiver r, MediaStream[] s) { }
    public void onTrack(RtpTransceiver t) { }
  }
}

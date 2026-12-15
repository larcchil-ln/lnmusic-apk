package com.lnmusic.app;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ArgbEvaluator;
import android.animation.ObjectAnimator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.Editable;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.text.method.HideReturnsTransformationMethod;
import android.text.method.PasswordTransformationMethod;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.view.animation.PathInterpolator;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsAnimationCompat;
import androidx.core.view.WindowInsetsCompat;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import android.graphics.Bitmap;
import android.graphics.Path;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.StyleSpan;
import android.text.style.UnderlineSpan;
import java.util.Random;

/**
 * Login native LNMusic (Masuk / Daftar) memakai akun Supabase yang sama dengan LNChat.
 * Tampilan: lampu gantung + maskot robot + kartu kaca di atas latar kaca berembun.
 * Menjadi activity peluncur: kalau sesi sudah ada, langsung diteruskan ke MainActivity tanpa menampilkan apa pun.
 * Sesi disimpan lewat NativeAuthPlugin lalu dipasang ke localStorage WebView oleh ln-auth.js (hasil patch-nativelogin.py).
 */
public class LoginActivity extends Activity {
  static final String EXTRA_LOGGED_OUT = "ln_logged_out";
  private static final String HOME = "https://lnmusic.web.id";
  private static final int G = 0xFF3DF2B6, ERR = 0xFFFB7185, MUTED = 0xFF8DA196, SUBC = 0xFFB4C4BC, HINTC = 0xFF7C8F87, LINE = 0x4D3DF2B6, ACT = 0xFF03241A;
  private static final PathInterpolator EASE = new PathInterpolator(0.2f, 0.9f, 0.25f, 1f);
  private static final int ID_NAME = 0x4C4E0001, ID_USER = 0x4C4E0002, ID_MAIL = 0x4C4E0003, ID_PASS = 0x4C4E0004;

  // Teks tampilan (gaya video). Ubah di sini kalau mau diganti bahasa Indonesia.
  private static final String[] T_IN = { "Welcome ", "Back." }, T_UP = { "Create ", "Account." };
  private static final String SUB_IN = "Pull the cord to illuminate your path", SUB_UP = "Step into the light and make it yours";
  private static final String BTN_IN = "SIGN IN  \u2192", BTN_UP = "SIGN UP  \u2192";

  private final Handler ui = new Handler(Looper.getMainLooper());
  private final ExecutorService ex = Executors.newFixedThreadPool(2);
  private volatile boolean dead;
  private boolean busy, up = false, passShown;
  private volatile Cfg cfg;
  private int seqU, seqN, cardInnerW;
  private Runnable timerU, timerN;
  private ValueAnimator expandAnim;
  private Runnable shineRun;

  private BgView bg;
  private StageView stage;
  private ScrollView scroll;
  private LinearLayout content, upBox;
  private GlassCard card;
  private FrameLayout btn;
  private TextView title, sub, msg, hintName, hintUser, btnLabel, btnBusyTxt, btnOk, switchLink;
  private EyeView eye;
  private ProgressBar spinner;
  private LinearLayout btnBusy;
  private Field fName, fUser, fMail, fPass;

  // ======================================================= siklus hidup
  @Override
  protected void onCreate(Bundle saved) {
    super.onCreate(saved);
    if (NativeAuthPlugin.hasSession(this)) { forward(); return; }

    Window w = getWindow();
    WindowCompat.setDecorFitsSystemWindows(w, false);
    w.setStatusBarColor(Color.TRANSPARENT);
    w.setNavigationBarColor(Color.TRANSPARENT);
    if (Build.VERSION.SDK_INT >= 29) w.setNavigationBarContrastEnforced(false);
    if (Build.VERSION.SDK_INT >= 28) w.getAttributes().layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
    w.setBackgroundDrawable(new ColorDrawable(0xFF0A0B0C));
    w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    WindowCompat.getInsetsController(w, w.getDecorView()).setAppearanceLightStatusBars(false);
    WindowCompat.getInsetsController(w, w.getDecorView()).setAppearanceLightNavigationBars(false);

    String[] c = NativeAuthPlugin.loadCfg(this);
    if (c != null) cfg = new Cfg(c[0], c[1]);
    prefetchCfg();

    setContentView(buildUi());
    setMode(false, true);
    if (getIntent() != null && getIntent().getBooleanExtra(EXTRA_LOGGED_OUT, false)) say("Kamu sudah keluar.", true);
    intro();
  }

  @Override
  protected void onDestroy() {
    dead = true;
    ui.removeCallbacksAndMessages(null);
    ex.shutdownNow();
    super.onDestroy();
  }

  /** Sesi sudah ada: lanjut ke app utama, bawa serta data/extra dari intent peluncur (mis. link undangan). */
  private void forward() {
    Intent src = getIntent();
    Intent i = new Intent(this, MainActivity.class);
    if (src != null) {
      if (src.getData() != null) i.setData(src.getData());
      if (src.getExtras() != null) i.putExtras(src.getExtras());
    }
    startActivity(i);
    finish();
    overridePendingTransition(0, 0);
  }

  private void goMain() {
    if (dead) return;
    startActivity(new Intent(this, MainActivity.class));
    finish();
    overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out);
  }

  // ======================================================= helpers kecil
  private int dp(float v) { return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()); }

  private static GradientDrawable round(int color, float radiusPx) {
    GradientDrawable g = new GradientDrawable();
    g.setColor(color);
    g.setCornerRadius(radiusPx);
    return g;
  }

  private boolean reduceMotion() {
    try { return Settings.Global.getFloat(getContentResolver(), Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f; } catch (Exception e) { return false; }
  }

  private boolean online() {
    try {
      ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
      NetworkInfo ni = cm == null ? null : cm.getActiveNetworkInfo();
      return ni == null ? true : ni.isConnected();   // ragu = coba saja; kegagalan jaringan ditangani di bawah
    } catch (Exception e) { return true; }
  }

  private void haptic(boolean ok) {
    try {
      int c = Build.VERSION.SDK_INT >= 30
        ? (ok ? HapticFeedbackConstants.CONFIRM : HapticFeedbackConstants.REJECT)
        : (ok ? HapticFeedbackConstants.KEYBOARD_TAP : HapticFeedbackConstants.LONG_PRESS);
      card.performHapticFeedback(c);
    } catch (Exception e) { /* tidak penting */ }
  }

  private void hideKeyboard() {
    try {
      View f = getCurrentFocus();
      if (f != null) {
        ((InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(f.getWindowToken(), 0);
        f.clearFocus();
      }
    } catch (Exception e) { /* tidak penting */ }
  }


  // ======================================================= tampilan
  private View buildUi() {
    final FrameLayout root = new FrameLayout(this);
    bg = new BgView(this, reduceMotion());
    root.addView(bg, new FrameLayout.LayoutParams(-1, -1));

    scroll = new ScrollView(this);
    scroll.setFillViewport(true);
    scroll.setClipToPadding(false);
    scroll.setVerticalScrollBarEnabled(false);
    scroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
    root.addView(scroll, new FrameLayout.LayoutParams(-1, -1));

    content = new LinearLayout(this);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setGravity(Gravity.CENTER_HORIZONTAL);
    content.setClipChildren(false);
    scroll.addView(content, new FrameLayout.LayoutParams(-1, -2));

    // lampu + robot (tap lampu / kabelnya untuk menyalakan atau mematikan cahaya)
    stage = new StageView(this, reduceMotion(), bg);
    content.addView(stage, new LinearLayout.LayoutParams(-1, -2));

    final int cardW = Math.min(dp(400), getResources().getDisplayMetrics().widthPixels - dp(40));
    cardInnerW = cardW - dp(44);
    card = new GlassCard(this);
    card.setOrientation(LinearLayout.VERTICAL);
    card.setPadding(dp(22), dp(24), dp(22), dp(18));
    card.setClipChildren(false);
    card.setClipToPadding(false);
    content.addView(card, lp(cardW, -2, 0, 0, 0, dp(28)));

    title = text("", 30, Color.WHITE, true);
    title.setLetterSpacing(-0.02f);
    card.addView(title, lp(-1, -2, 0, 0, 0, dp(6)));
    sub = text(SUB_IN, 13, SUBC, false);
    card.addView(sub, lp(-1, -2, 0, 0, 0, dp(20)));

    // kolom khusus Daftar (animasi buka/tutup)
    upBox = new LinearLayout(this);
    upBox.setOrientation(LinearLayout.VERTICAL);
    upBox.setClipChildren(false);
    fName = new Field(this, "Your name", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS | InputType.TYPE_TEXT_VARIATION_PERSON_NAME, false, Field.ICON_USER);
    fName.et.setId(ID_NAME);
    fName.et.setFilters(new InputFilter[] { new InputFilter.LengthFilter(40) });
    fName.et.setImeOptions(EditorInfo.IME_ACTION_NEXT);
    fUser = new Field(this, "username", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS, false, Field.ICON_AT);
    fUser.et.setId(ID_USER);
    fUser.et.setImeOptions(EditorInfo.IME_ACTION_NEXT);
    fUser.et.setFilters(new InputFilter[] { new InputFilter.LengthFilter(20), new InputFilter() {
      @Override public CharSequence filter(CharSequence src, int s, int e, android.text.Spanned d, int ds, int de) {
        StringBuilder sb = new StringBuilder();
        for (int i = s; i < e; i++) { char ch = src.charAt(i); if (!Character.isWhitespace(ch)) sb.append(Character.toLowerCase(ch)); }
        return sb.toString();
      }
    } });
    hintName = hintView();
    hintUser = hintView();
    upBox.addView(labeled("DISPLAY NAME", fName, hintName), lp(-1, -2, 0, 0, 0, dp(14)));
    upBox.addView(labeled("USERNAME", fUser, hintUser), lp(-1, -2, 0, 0, 0, dp(14)));
    card.addView(upBox, lp(-1, 0, 0, 0, 0, 0));

    fMail = new Field(this, "you@example.com", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS, false, Field.ICON_MAIL);
    fMail.et.setId(ID_MAIL);
    fMail.et.setImeOptions(EditorInfo.IME_ACTION_NEXT);
    card.addView(labeled("EMAIL", fMail, null), lp(-1, -2, 0, 0, 0, dp(14)));

    fPass = new Field(this, "Min. 6 characters", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD, true, Field.ICON_LOCK);
    fPass.et.setId(ID_PASS);
    fPass.et.setImeOptions(EditorInfo.IME_ACTION_GO);
    fPass.et.setOnEditorActionListener(new TextView.OnEditorActionListener() {
      @Override public boolean onEditorAction(TextView v, int actionId, android.view.KeyEvent ev) {
        if (actionId == EditorInfo.IME_ACTION_GO || actionId == EditorInfo.IME_ACTION_DONE) { submit(); return true; }
        return false;
      }
    });
    eye = new EyeView(this);
    eye.setContentDescription("Tampilkan kata sandi");
    eye.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { togglePass(); } });
    fPass.addView(eye, new FrameLayout.LayoutParams(dp(48), -1, Gravity.END | Gravity.CENTER_VERTICAL));
    card.addView(labeled("PASSWORD", fPass, null), lp(-1, -2, 0, 0, 0, dp(14)));

    msg = text("", 13, ERR, false);
    msg.setLineSpacing(0, 1.2f);
    msg.setVisibility(View.GONE);
    msg.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
    card.addView(msg, lp(-1, -2, dp(2), 0, dp(2), dp(12)));

    card.addView(buildButton(), lp(-1, dp(52), 0, dp(4), 0, 0));

    switchLink = text("", 13, SUBC, false);
    switchLink.setGravity(Gravity.CENTER);
    switchLink.setPadding(0, dp(10), 0, dp(6));
    switchLink.setClickable(true);
    switchLink.setFocusable(true);
    switchLink.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { if (!busy) setMode(!up, false); } });
    card.addView(switchLink, lp(-1, -2, 0, dp(10), 0, 0));

    // ketikan: equalizer/cahaya ikut berdenyut, robot melirik mengikuti isian
    Field[] all = { fName, fUser, fMail, fPass };
    for (final Field f : all) {
      f.et.addTextChangedListener(new TextWatcher() {
        @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
        @Override public void onTextChanged(CharSequence s, int a, int b, int c) { bg.pulse(0.5f); stage.typed(s.length()); }
        @Override public void afterTextChanged(Editable s) { f.setBad(false); }
      });
      f.onFocus = new Runnable() { @Override public void run() { reveal(f); refreshMood(); } };
      f.onBlur = new Runnable() { @Override public void run() { refreshMood(); } };
    }
    fUser.et.addTextChangedListener(new SimpleWatcher() { @Override public void after() { live(true); } });
    fName.et.addTextChangedListener(new SimpleWatcher() { @Override public void after() { live(false); } });

    // sisipan jendela: poni, bilah sistem, dan keyboard (ikut beranimasi halus)
    ViewCompat.setOnApplyWindowInsetsListener(root, new androidx.core.view.OnApplyWindowInsetsListener() {
      @Override public WindowInsetsCompat onApplyWindowInsets(View v, WindowInsetsCompat in) { applyInsets(in); return in; }
    });
    ViewCompat.setWindowInsetsAnimationCallback(root, new WindowInsetsAnimationCompat.Callback(WindowInsetsAnimationCompat.Callback.DISPATCH_MODE_CONTINUE_ON_SUBTREE) {
      @Override public WindowInsetsCompat onProgress(WindowInsetsCompat insets, List<WindowInsetsAnimationCompat> running) { applyInsets(insets); return insets; }
    });
    return root;
  }

  private void applyInsets(WindowInsetsCompat in) {
    Insets sb = in.getInsets(WindowInsetsCompat.Type.systemBars());
    Insets ime = in.getInsets(WindowInsetsCompat.Type.ime());
    // lampu menggantung dari tepi atas layar, jadi tanpa padding atas; stage menambah tinggi sebesar poni/status bar
    scroll.setPadding(sb.left, 0, sb.right, Math.max(sb.bottom, ime.bottom) + dp(20));
    stage.setTopInset(sb.top);
  }

  /** Label kecil huruf kapital di atas kolom isian (gaya video) */
  private LinearLayout labeled(String label, Field f, TextView hint) {
    LinearLayout col = new LinearLayout(this);
    col.setOrientation(LinearLayout.VERTICAL);
    col.setClipChildren(false);
    TextView l = text(label, 10.5f, 0xFF8FE3C6, true);
    l.setLetterSpacing(0.14f);
    col.addView(l, lp(-1, -2, dp(2), 0, 0, dp(6)));
    col.addView(f, lp(-1, dp(48), 0, 0, 0, 0));
    if (hint != null) col.addView(hint, lp(-1, -2, dp(4), dp(5), dp(4), 0));
    return col;
  }

  private View buildButton() {
    btn = new FrameLayout(this);
    GradientDrawable bb = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[] { 0xFF5BF9C8, 0xFF1FD3A2 });
    bb.setCornerRadius(dp(12));
    btn.setBackground(bb);
    btn.setElevation(dp(8));
    if (Build.VERSION.SDK_INT >= 28) { btn.setOutlineSpotShadowColor(G); btn.setOutlineAmbientShadowColor(G); }
    btn.setClipToOutline(true);
    btn.setClickable(true);
    btn.setFocusable(true);

    View shine = new View(this);
    shine.setTag("shine");
    shine.setAlpha(0f);
    shine.setBackground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[] { 0x00FFFFFF, 0x66FFFFFF, 0x00FFFFFF }));
    btn.addView(shine, new FrameLayout.LayoutParams(dp(70), -1));

    btnLabel = text(BTN_IN, 14, ACT, true);
    btnLabel.setLetterSpacing(0.1f);
    btnLabel.setGravity(Gravity.CENTER);
    btn.addView(btnLabel, new FrameLayout.LayoutParams(-1, -1));

    btnBusy = new LinearLayout(this);
    btnBusy.setOrientation(LinearLayout.HORIZONTAL);
    btnBusy.setGravity(Gravity.CENTER);
    spinner = new ProgressBar(this);
    spinner.setIndeterminate(true);
    spinner.getIndeterminateDrawable().setColorFilter(ACT, PorterDuff.Mode.SRC_IN);
    btnBusy.addView(spinner, new LinearLayout.LayoutParams(dp(20), dp(20)));
    btnBusyTxt = text("Memeriksa akun", 14, ACT, true);
    btnBusyTxt.setPadding(dp(10), 0, 0, 0);
    btnBusy.addView(btnBusyTxt);
    btnBusy.setAlpha(0f);
    btnBusy.setTranslationY(dp(14));
    btn.addView(btnBusy, new FrameLayout.LayoutParams(-1, -1));

    btnOk = text("\u2713", 26, ACT, true);
    btnOk.setGravity(Gravity.CENTER);
    btnOk.setAlpha(0f);
    btnOk.setTranslationY(dp(14));
    btn.addView(btnOk, new FrameLayout.LayoutParams(-1, -1));

    btn.setOnTouchListener(new View.OnTouchListener() {
      @Override public boolean onTouch(View v, MotionEvent e) {
        int a = e.getActionMasked();
        if (a == MotionEvent.ACTION_DOWN) v.animate().scaleX(0.98f).scaleY(0.98f).setDuration(90).start();
        else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL) v.animate().scaleX(1f).scaleY(1f).setDuration(160).start();
        return false;
      }
    });
    btn.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { submit(); } });
    return btn;
  }

  private TextView text(String s, float sp, int color, boolean bold) {
    TextView t = new TextView(this);
    t.setText(s);
    t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
    t.setTextColor(color);
    t.setTypeface(Typeface.create("sans-serif", bold ? Typeface.BOLD : Typeface.NORMAL));
    t.setIncludeFontPadding(false);
    return t;
  }

  private TextView hintView() {
    TextView h = text("", 12, HINTC, false);
    h.setVisibility(View.GONE);
    return h;
  }

  private LinearLayout.LayoutParams lp(int w, int h, int l, int t, int r, int b) {
    LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(w, h);
    p.setMargins(l, t, r, b);
    return p;
  }


  // ======================================================= animasi masuk & interaksi
  /** Urutan pembuka: gelap -> lampu berkedip menyala -> robot muncul -> kartu kaca naik. */
  private void intro() {
    if (reduceMotion()) { stage.lightOn(false); startShine(); return; }
    card.setAlpha(0f);
    card.setTranslationY(dp(46));
    int n = card.getChildCount();
    for (int i = 0; i < n; i++) card.getChildAt(i).setAlpha(0f);
    ui.postDelayed(new Runnable() { @Override public void run() { if (!dead) stage.lightOn(true); } }, 350);
    ui.postDelayed(new Runnable() { @Override public void run() { if (!dead) enter(); } }, 1150);
  }

  private void enter() {
    card.animate().cancel();
    card.animate().alpha(1f).translationY(0f).setStartDelay(0).setDuration(650).setInterpolator(EASE).start();
    int n = card.getChildCount();
    for (int i = 0; i < n; i++) {
      View v = card.getChildAt(i);
      v.animate().cancel();
      v.setTranslationY(dp(26));
      v.animate().alpha(1f).translationY(0f).setStartDelay(120L + i * 70L).setDuration(560).setInterpolator(new android.view.animation.OvershootInterpolator(1.05f)).start();
    }
    startShine();
  }

  /** Mood robot mengikuti fokus: sandi -> mata terpejam (terbuka kalau sandi ditampilkan), isian lain -> melirik ke form. */
  private void refreshMood() {
    if (stage == null) return;
    int m = StageView.IDLE;
    if (fPass.et.hasFocus()) m = passShown ? StageView.WATCH : StageView.HIDE;
    else if (fMail.et.hasFocus() || fUser.et.hasFocus() || fName.et.hasFocus()) m = StageView.WATCH;
    stage.setMood(m);
  }

  /** kilau tipis menyapu tombol tiap beberapa detik, hanya saat form tampil dan tidak sibuk */
  private void startShine() {
    if (reduceMotion() || btn == null) return;
    if (shineRun != null) ui.removeCallbacks(shineRun);
    shineRun = new Runnable() {
      @Override public void run() {
        if (dead) return;
        if (!busy && btn.getWidth() > 0) {
          View sh = btn.findViewWithTag("shine");
          if (sh != null) {
            sh.setTranslationX(-dp(90));
            sh.setAlpha(1f);
            sh.animate().cancel();
            sh.animate().translationX(btn.getWidth() + dp(20)).setDuration(900).setStartDelay(0).setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator()).start();
          }
        }
        ui.postDelayed(this, 3600);
      }
    };
    ui.postDelayed(shineRun, 1500);
  }

  /** dorongan kecil saat Masuk/Daftar berganti supaya kolom terasa hidup */
  private void bump(View v, long delay) {
    if (v == null || reduceMotion()) return;
    v.animate().cancel();
    v.setAlpha(0.35f);
    v.setTranslationY(dp(14));
    v.animate().alpha(1f).translationY(0f).setStartDelay(delay).setDuration(460).setInterpolator(new android.view.animation.OvershootInterpolator(1.3f)).start();
  }


  private void shake() {
    haptic(false);
    stage.sad();
    if (reduceMotion()) return;
    ObjectAnimator a = ObjectAnimator.ofFloat(card, "translationX", 0, -dp(9), dp(8), -dp(5), dp(3), 0);
    a.setDuration(450);
    a.start();
  }

  private void reveal(final View field) {
    scroll.postDelayed(new Runnable() {
      @Override public void run() {
        int y = 0;
        View v = field;
        while (v != null && v != content) { y += v.getTop(); v = (v.getParent() instanceof View) ? (View) v.getParent() : null; }
        scroll.smoothScrollTo(0, Math.max(0, y - dp(120)));
      }
    }, 320);
  }

  // ======================================================= mode Masuk / Daftar
  private void setMode(boolean toUp, boolean init) {
    if (!init && toUp == up) return;
    up = toUp;
    if (!init) fPass.et.setText("");
    swapTitle(init);
    swap(sub, up ? SUB_UP : SUB_IN, init);
    btnLabel.setText(up ? BTN_UP : BTN_IN);
    btnBusyTxt.setText(up ? "Membuat akun" : "Memeriksa akun");
    fName.et.setEnabled(up);
    fUser.et.setEnabled(up);
    hint(hintName, "", 0);
    hint(hintUser, "", 0);
    say("", false);
    expand(upBox, up, !init);
    setLink();
    if (!init) { bump(fMail, 40); bump(fPass, 100); bump(btn, 160); }
    if (Build.VERSION.SDK_INT >= 26) {
      fMail.et.setAutofillHints(up ? new String[] { View.AUTOFILL_HINT_EMAIL_ADDRESS } : new String[] { View.AUTOFILL_HINT_EMAIL_ADDRESS, View.AUTOFILL_HINT_USERNAME });
      fPass.et.setAutofillHints(up ? "newPassword" : View.AUTOFILL_HINT_PASSWORD);
      fUser.et.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
      fName.et.setAutofillHints(View.AUTOFILL_HINT_NAME);
    }
    if (up) { live(true); live(false); }
  }

  /** "Welcome Back." dengan kata terakhir berwarna mint */
  private CharSequence titleText() {
    String[] p = up ? T_UP : T_IN;
    SpannableString s = new SpannableString(p[0] + p[1]);
    s.setSpan(new ForegroundColorSpan(G), p[0].length(), s.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    return s;
  }

  private void swapTitle(boolean instant) {
    if (instant || reduceMotion()) { title.setText(titleText()); return; }
    title.animate().cancel();
    title.animate().alpha(0f).setDuration(90).withEndAction(new Runnable() {
      @Override public void run() { title.setText(titleText()); title.animate().alpha(1f).setDuration(160).start(); }
    }).start();
  }

  /** Tautan di bawah tombol untuk pindah Masuk <-> Daftar */
  private void setLink() {
    String a = up ? "Already have an account?  " : "New here?  ", b = up ? "Sign in" : "Create an account";
    SpannableString s = new SpannableString(a + b);
    int st = a.length(), en = s.length();
    s.setSpan(new ForegroundColorSpan(G), st, en, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    s.setSpan(new UnderlineSpan(), st, en, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    s.setSpan(new StyleSpan(Typeface.BOLD), st, en, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    switchLink.setText(s);
  }

  private void swap(final TextView t, final String s, boolean instant) {
    if (instant || reduceMotion()) { t.setText(s); return; }
    t.animate().cancel();
    t.animate().alpha(0f).setDuration(90).withEndAction(new Runnable() {
      @Override public void run() { t.setText(s); t.animate().alpha(1f).setDuration(160).start(); }
    }).start();
  }

  private void expand(final View v, final boolean show, boolean animate) {
    if (expandAnim != null) expandAnim.cancel();
    final ViewGroup.LayoutParams p = v.getLayoutParams();
    if (!animate || reduceMotion()) {
      p.height = show ? ViewGroup.LayoutParams.WRAP_CONTENT : 0;
      v.setVisibility(show ? View.VISIBLE : View.GONE);
      v.setAlpha(show ? 1f : 0f);
      v.setLayoutParams(p);
      return;
    }
    int w = cardInnerW;
    v.setVisibility(View.VISIBLE);
    v.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
    final int full = v.getMeasuredHeight();
    final int from = Math.max(0, v.getHeight());
    final int to = show ? full : 0;
    expandAnim = ValueAnimator.ofInt(from, to);
    expandAnim.setDuration(380);
    expandAnim.setInterpolator(EASE);
    expandAnim.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
      @Override public void onAnimationUpdate(ValueAnimator a) {
        p.height = (Integer) a.getAnimatedValue();
        v.setAlpha(full == 0 ? 1f : Math.min(1f, p.height / (float) full));
        v.setLayoutParams(p);
      }
    });
    expandAnim.addListener(new AnimatorListenerAdapter() {
      private boolean cancelled;
      @Override public void onAnimationCancel(Animator a) { cancelled = true; }
      @Override public void onAnimationEnd(Animator a) {
        if (cancelled) return;
        if (show) { p.height = ViewGroup.LayoutParams.WRAP_CONTENT; v.setAlpha(1f); } else { v.setVisibility(View.GONE); }
        v.setLayoutParams(p);
      }
    });
    expandAnim.start();
  }

  private void togglePass() {
    passShown = !passShown;
    int sel = fPass.et.getSelectionEnd();
    fPass.et.setTransformationMethod(passShown ? HideReturnsTransformationMethod.getInstance() : PasswordTransformationMethod.getInstance());
    fPass.et.setSelection(Math.max(0, Math.min(sel, fPass.et.length())));
    eye.setShown(passShown, !reduceMotion());
    refreshMood();
    if (!reduceMotion()) {
      eye.animate().cancel();
      eye.setScaleX(0.78f);
      eye.setScaleY(0.78f);
      eye.animate().scaleX(1f).scaleY(1f).setDuration(380).setInterpolator(new android.view.animation.OvershootInterpolator(3f)).start();
    }
    eye.setContentDescription(passShown ? "Sembunyikan kata sandi" : "Tampilkan kata sandi");
  }

  private void say(String t, boolean ok) {
    msg.setText(t);
    msg.setTextColor(ok ? G : ERR);
    msg.setVisibility(TextUtils.isEmpty(t) ? View.GONE : View.VISIBLE);
    if (!TextUtils.isEmpty(t) && !reduceMotion()) {
      msg.setAlpha(0f);
      msg.setTranslationY(-dp(8));
      msg.animate().alpha(1f).translationY(0f).setDuration(380).setInterpolator(new android.view.animation.OvershootInterpolator(1.6f)).start();
    }
  }

  /** kind: 0 netral, 1 ok, 2 salah */
  private void hint(TextView h, String t, int kind) {
    h.setText(t);
    h.setTextColor(kind == 1 ? G : kind == 2 ? ERR : HINTC);
    h.setVisibility(TextUtils.isEmpty(t) ? View.GONE : View.VISIBLE);
  }

  private void setBusy(boolean on) {
    busy = on;
    btn.setEnabled(!on);
    btnState(on ? 1 : 0);
  }

  private void btnState(int s) {
    fade(btnLabel, s == 0, -dp(14));
    fade(btnBusy, s == 1, dp(14));
    fade(btnOk, s == 2, dp(14));
  }

  private void fade(View v, boolean on, float hiddenY) {
    v.animate().cancel();
    if (on) { v.setScaleX(0.7f); v.setScaleY(0.7f); }
    v.animate().alpha(on ? 1f : 0f).translationY(on ? 0f : hiddenY).scaleX(on ? 1f : 0.85f).scaleY(on ? 1f : 0.85f)
      .setDuration(on ? 420 : 220).setInterpolator(on ? new android.view.animation.OvershootInterpolator(2.2f) : new android.view.animation.DecelerateInterpolator()).start();
  }

  // ======================================================= logika akun
  private void submit() {
    if (busy) return;
    say("", false);
    final String mail = fMail.et.getText().toString().trim();
    final String pw = fPass.et.getText().toString();
    final String us = fUser.et.getText().toString().trim().toLowerCase();
    final String nm = fName.et.getText().toString().trim();
    if (mail.isEmpty() || pw.length() < 6) { say("Isi email dan kata sandi (min. 6 karakter).", false); shake(); return; }
    if (!online()) { say("Tidak ada internet. Sambungkan dulu untuk masuk atau mendaftar.", false); shake(); return; }
    if (up) {
      if (nm.length() < 2) { bad(fName, hintName, "Isi nama tampilan (min. 2 karakter)"); return; }
      if (!us.matches("^[a-z0-9_]{3,20}$")) { bad(fUser, hintUser, "3\u201320 karakter: huruf kecil, angka, atau _"); return; }
    }
    hideKeyboard();
    setBusy(true);
    final boolean signUp = up;
    ex.execute(new Runnable() {
      @Override public void run() {
        try {
          Cfg c = cfg();
          if (signUp) {
            Boolean uOk = avail(c, true, us), nOk = avail(c, false, nm);
            if (Boolean.FALSE.equals(nOk)) { postBad(fName, hintName, "Nama sudah dipakai, pilih nama lain"); return; }
            if (Boolean.FALSE.equals(uOk)) { postBad(fUser, hintUser, "Username sudah dipakai"); return; }
            JSONObject data = new JSONObject().put("username", us).put("display_name", nm);
            Resp r = http("POST", c.url + "/auth/v1/signup", c.key, null, new JSONObject().put("email", mail).put("password", pw).put("data", data).toString());
            if (r.code / 100 != 2) throw new ApiErr(friendly(r));
            JSONObject j = new JSONObject(r.body);
            if (!j.has("access_token")) { postConfirm(); return; }
            onAuthed(c, j, true, nm);
          } else {
            Resp r = http("POST", c.url + "/auth/v1/token?grant_type=password", c.key, null, new JSONObject().put("email", mail).put("password", pw).toString());
            if (r.code / 100 != 2) throw new ApiErr(friendly(r));
            onAuthed(c, new JSONObject(r.body), false, null);
          }
        } catch (final ApiErr e) {
          postFail(e.getMessage());
        } catch (Throwable t) {
          postFail("Tidak bisa terhubung ke server. Periksa internet lalu coba lagi.");
        }
      }
    });
  }

  /** Nama akun untuk sapaan: nama tampilan, lalu username, lalu bagian depan email. */
  private static String nameOf(JSONObject session, String given) {
    if (given != null && !given.trim().isEmpty()) return given.trim();
    try {
      JSONObject u = session.optJSONObject("user");
      if (u != null) {
        JSONObject md = u.optJSONObject("user_metadata");
        if (md != null) {
          String n = md.optString("display_name", "").trim();
          if (n.isEmpty()) n = md.optString("username", "").trim();
          if (!n.isEmpty()) return n;
        }
        String em = u.optString("email", "");
        int at = em.indexOf('@');
        if (at > 0) return em.substring(0, at);
      }
    } catch (Exception e) { /* tanpa nama: sapaan tanpa nama */ }
    return "";
  }

  private void onAuthed(Cfg c, JSONObject session, boolean signUp, String givenName) throws Exception {
    if (!session.has("expires_at") && session.has("expires_in")) session.put("expires_at", System.currentTimeMillis() / 1000L + session.optLong("expires_in", 3600));
    final String head = signUp ? "Welcome" : "Welcome back";
    final String name = nameOf(session, givenName);
    NativeAuthPlugin.save(this, c.url, c.key, session.toString());
    NativeAuthPlugin.markFresh(this, name.isEmpty() ? head : head + "\n" + name);
    ui.post(new Runnable() {
      @Override public void run() {
        if (dead) return;
        btnState(2);
        haptic(true);
        bg.pulse(1f);
        stage.happy();
        if (!reduceMotion()) {
          card.animate().cancel();
          card.animate().alpha(0f).translationY(-dp(18)).scaleX(1.03f).scaleY(1.03f).setStartDelay(420).setDuration(260).setInterpolator(new android.view.animation.AccelerateInterpolator()).start();
        }
        try { if (Build.VERSION.SDK_INT >= 26) getSystemService(android.view.autofill.AutofillManager.class).commit(); } catch (Exception e) { /* tidak penting */ }
        ui.postDelayed(new Runnable() { @Override public void run() { goMain(); } }, reduceMotion() ? 300 : 800);
      }
    });
  }

  private void postFail(final String m) {
    ui.post(new Runnable() { @Override public void run() { if (dead) return; setBusy(false); say(m, false); shake(); } });
  }

  private void postBad(final Field f, final TextView h, final String m) {
    ui.post(new Runnable() { @Override public void run() { if (dead) return; setBusy(false); bad(f, h, m); } });
  }

  private void postConfirm() {
    ui.post(new Runnable() {
      @Override public void run() {
        if (dead) return;
        setBusy(false);
        setMode(false, false);
        say("Akun dibuat. Cek email untuk konfirmasi, lalu masuk.", true);
      }
    });
  }

  private void bad(Field f, TextView h, String m) {
    hint(h, m, 2);
    f.setBad(true);
    f.et.requestFocus();
    shake();
  }

  /** Cek ketersediaan nama/username sambil mengetik (ditunda 450 ms) */
  private void live(final boolean user) {
    final Field f = user ? fUser : fName;
    final TextView h = user ? hintUser : hintName;
    Runnable old = user ? timerU : timerN;
    if (old != null) ui.removeCallbacks(old);
    final int id = user ? ++seqU : ++seqN;
    String v = f.et.getText().toString().trim();
    if (user) v = v.toLowerCase();
    final String val = v;
    if (!up || val.isEmpty() || (!user && val.length() < 2)) { hint(h, "", 0); return; }
    if (user && !val.matches("^[a-z0-9_]{3,20}$")) { hint(h, "3\u201320 karakter: huruf kecil, angka, atau _", 2); return; }
    hint(h, "Memeriksa\u2026", 0);
    Runnable r = new Runnable() {
      @Override public void run() {
        ex.execute(new Runnable() {
          @Override public void run() {
            Boolean ok = null;
            try { ok = avail(cfg(), user, val); } catch (Throwable t) { /* diam */ }
            final Boolean res = ok;
            ui.post(new Runnable() {
              @Override public void run() {
                if (dead || id != (user ? seqU : seqN)) return;
                if (res == null) hint(h, "", 0);
                else if (!res) hint(h, user ? "Username sudah dipakai" : "Nama sudah dipakai, pilih nama lain", 2);
                else hint(h, user ? "Username tersedia" : "Nama tersedia", 1);
              }
            });
          }
        });
      }
    };
    if (user) timerU = r; else timerN = r;
    ui.postDelayed(r, 450);
  }

  // ======================================================= jaringan (Supabase REST)
  static class Cfg {
    final String url, key;
    Cfg(String u, String k) { url = u.replaceAll("/+$", ""); key = k; }
  }

  static class Resp { int code; String body = ""; }

  static class ApiErr extends Exception { ApiErr(String m) { super(m); } }

  private synchronized Cfg cfg() throws Exception {
    if (cfg != null) return cfg;
    Cfg c = fetchCfg();
    cfg = c;
    NativeAuthPlugin.saveCfg(this, c.url, c.key);
    return c;
  }

  // Coba sampai 3x (server Vercel kadang telat bangun / sibuk). Pesan galat menyertakan kode HTTP supaya penyebabnya kelihatan.
  private Cfg fetchCfg() throws Exception {
    String why = "";
    for (int a = 0; a < 3; a++) {
      try {
        Resp r = http("GET", HOME + "/api/chat-config", null, null, null);
        if (r.code / 100 != 2) { why = "kode " + r.code; }
        else {
          JSONObject j = new JSONObject(r.body);
          if (j.optString("url").isEmpty() || j.optString("key").isEmpty()) why = "konfigurasi kosong";
          else return new Cfg(j.getString("url"), j.getString("key"));
        }
      } catch (Exception e) { why = "tidak terhubung"; }
      if (a < 2) { try { Thread.sleep(700L * (a + 1)); } catch (InterruptedException ie) { break; } }
    }
    throw new ApiErr("Server belum siap (" + why + "). Coba lagi sebentar lagi.");
  }

  private void prefetchCfg() {
    ex.execute(new Runnable() {
      @Override public void run() {
        try { Cfg c = fetchCfg(); cfg = c; NativeAuthPlugin.saveCfg(LoginActivity.this, c.url, c.key); } catch (Throwable t) { /* pakai cadangan tersimpan */ }
      }
    });
  }

  private Boolean avail(Cfg c, boolean user, String val) {
    try {
      JSONObject b = new JSONObject();
      b.put("p_username", user ? val : JSONObject.NULL);
      b.put("p_name", user ? JSONObject.NULL : val);
      Resp r = http("POST", c.url + "/rest/v1/rpc/name_available", c.key, c.key, b.toString());
      if (r.code / 100 != 2) return null;
      String s = r.body.trim();
      JSONObject o = s.startsWith("[") ? new JSONArray(s).optJSONObject(0) : new JSONObject(s);
      if (o == null) return null;
      return !o.optBoolean(user ? "username_taken" : "name_taken", false);
    } catch (Exception e) { return null; }
  }

  private static Resp http(String method, String url, String apikey, String bearer, String body) throws Exception {
    HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
    try {
      c.setRequestMethod(method);
      c.setConnectTimeout(10000);
      c.setReadTimeout(20000);
      c.setRequestProperty("Accept", "application/json");
      // Beberapa filter bot (Vercel Firewall / operator) menolak User-Agent bawaan Java ("Dalvik/...") dengan 403.
      // Pakai UA ala Chrome Android; kata "LNMusicApp" di akhir memudahkan dikenali/di-whitelist di firewall.
      c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android " + Build.VERSION.RELEASE + "; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36 LNMusicApp");
      c.setRequestProperty("Accept-Language", "id-ID,id;q=0.9,en;q=0.8");
      if (apikey != null) c.setRequestProperty("apikey", apikey);
      if (bearer != null) c.setRequestProperty("Authorization", "Bearer " + bearer);
      if (body != null) {
        c.setDoOutput(true);
        c.setRequestProperty("Content-Type", "application/json");
        OutputStream os = c.getOutputStream();
        os.write(body.getBytes("UTF-8"));
        os.close();
      }
      Resp r = new Resp();
      r.code = c.getResponseCode();
      InputStream is = r.code >= 400 ? c.getErrorStream() : c.getInputStream();
      if (is != null) {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int n;
        while ((n = is.read(buf)) > 0) bo.write(buf, 0, n);
        is.close();
        r.body = bo.toString("UTF-8");
      }
      return r;
    } finally {
      c.disconnect();
    }
  }

  /** Terjemahan pesan galat Supabase ke bahasa yang ramah (sama dengan versi web) */
  private static String friendly(Resp r) {
    String m = "";
    try {
      JSONObject j = new JSONObject(r.body);
      m = j.optString("msg", j.optString("error_description", j.optString("message", j.optString("error", ""))));
    } catch (Exception e) { /* bukan JSON */ }
    String l = m.toLowerCase();
    if (r.code == 429 || l.contains("rate limit")) return "Terlalu banyak percobaan. Tunggu sebentar lalu coba lagi.";
    if (l.contains("invalid login")) return "Email atau kata sandi salah.";
    if (l.contains("already registered") || l.contains("already been registered")) return "Email ini sudah terdaftar. Silakan masuk.";
    if (l.contains("email not confirmed")) return "Email belum dikonfirmasi. Cek kotak masukmu.";
    if (l.contains("database error") || l.contains("duplicate") || l.contains("already")) return "Nama atau username sudah dipakai. Coba yang lain.";
    if (l.contains("password") && l.contains("least")) return "Kata sandi terlalu pendek.";
    if (l.contains("valid email") || l.contains("invalid email")) return "Format email tidak valid.";
    return m.isEmpty() ? "Gagal. Coba lagi." : m;
  }

  // ======================================================= komponen visual
  abstract static class SimpleWatcher implements TextWatcher {
    abstract void after();
    @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
    @Override public void onTextChanged(CharSequence s, int a, int b, int c) {}
    @Override public void afterTextChanged(Editable s) { after(); }
  }


  private static int mix(int a, int b, float t) {
    t = Math.max(0f, Math.min(1f, t));
    int aa = (int) (((a >>> 24) & 255) + (((b >>> 24) & 255) - ((a >>> 24) & 255)) * t);
    int rr = (int) (((a >> 16) & 255) + (((b >> 16) & 255) - ((a >> 16) & 255)) * t);
    int gg = (int) (((a >> 8) & 255) + (((b >> 8) & 255) - ((a >> 8) & 255)) * t);
    int bb = (int) ((a & 255) + ((b & 255) - (a & 255)) * t);
    return (aa << 24) | (rr << 16) | (gg << 8) | bb;
  }

  /** Kolom isian: kotak gelap, ikon di kiri, garis tepi mint yang menyala saat fokus */
  static class Field extends FrameLayout {
    static final int ICON_USER = 0, ICON_LOCK = 1, ICON_MAIL = 2, ICON_AT = 3;
    final EditText et;
    final GradientDrawable box;
    final float d;
    final IconView icon;
    Runnable onFocus, onBlur;
    private boolean focused, bad;
    private int stroke = LINE;
    private ValueAnimator strokeAnim;

    Field(Context c, String hint, int inputType, boolean password, int ic) {
      super(c);
      d = c.getResources().getDisplayMetrics().density;
      box = new GradientDrawable();
      box.setColor(0xA00A1411);
      box.setCornerRadius(12 * d);
      box.setStroke(Math.max(1, (int) d), LINE);
      setBackground(box);

      icon = new IconView(c, ic);
      addView(icon, new LayoutParams((int) (42 * d), -1, Gravity.START));

      et = new EditText(c);
      et.setBackground(null);
      et.setInputType(inputType);
      et.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));   // inputType sandi mengubah font jadi monospace
      et.setTextColor(Color.WHITE);
      et.setHint(hint);
      et.setHintTextColor(0x667C8F87);
      et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
      et.setHighlightColor(0x553DF2B6);
      et.setIncludeFontPadding(false);
      et.setGravity(Gravity.CENTER_VERTICAL);
      et.setPadding((int) (42 * d), 0, (int) ((password ? 48 : 14) * d), 0);
      addView(et, new LayoutParams(-1, -1));

      et.setOnFocusChangeListener(new OnFocusChangeListener() {
        @Override public void onFocusChange(View v, boolean f) {
          focused = f;
          icon.setActive(f);
          Field.this.animate().cancel();
          Field.this.animate().scaleX(f ? 1.015f : 1f).scaleY(f ? 1.015f : 1f).setDuration(f ? 280 : 180)
            .setInterpolator(f ? new android.view.animation.OvershootInterpolator(2f) : new android.view.animation.DecelerateInterpolator()).start();
          paintStroke(true);
          if (f && onFocus != null) onFocus.run();
          if (!f && onBlur != null) onBlur.run();
        }
      });
    }

    void setBad(boolean b) {
      if (bad == b) return;
      bad = b;
      paintStroke(true);
    }

    private void paintStroke(boolean animate) {
      final int to = bad ? ERR : focused ? G : LINE;
      final int w = (int) Math.max(1, (focused || bad ? 2 : 1) * d);
      if (strokeAnim != null) strokeAnim.cancel();
      if (!animate) { stroke = to; box.setStroke(w, to); return; }
      strokeAnim = ValueAnimator.ofObject(new ArgbEvaluator(), stroke, to);
      strokeAnim.setDuration(200);
      strokeAnim.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) { stroke = (Integer) a.getAnimatedValue(); box.setStroke(w, stroke); }
      });
      strokeAnim.start();
    }
  }

  /** Ikon garis kecil di kolom isian (orang, gembok, amplop, @) */
  static class IconView extends View {
    private final int kind;
    private final float d;
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final RectF r = new RectF();
    private float act;

    IconView(Context c, int kind) {
      super(c);
      this.kind = kind;
      d = c.getResources().getDisplayMetrics().density;
      p.setStrokeCap(Paint.Cap.ROUND);
      p.setStrokeJoin(Paint.Join.ROUND);
    }

    void setActive(boolean a) {
      ValueAnimator an = ValueAnimator.ofFloat(act, a ? 1f : 0f);
      an.setDuration(180);
      an.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator v) { act = (Float) v.getAnimatedValue(); invalidate(); }
      });
      an.start();
    }

    @Override protected void onDraw(Canvas cv) {
      float cx = getWidth() / 2f + 2 * d, cy = getHeight() / 2f;
      p.setStyle(Paint.Style.STROKE);
      p.setStrokeWidth(1.7f * d);
      p.setColor(mix(0xFF8FA39A, G, act));
      if (kind == Field.ICON_USER) {
        cv.drawCircle(cx, cy - 3.4f * d, 3.5f * d, p);
        r.set(cx - 6.5f * d, cy + 1.5f * d, cx + 6.5f * d, cy + 13f * d);
        cv.drawArc(r, 180, 180, false, p);
      } else if (kind == Field.ICON_LOCK) {
        r.set(cx - 6 * d, cy - 1 * d, cx + 6 * d, cy + 7.5f * d);
        cv.drawRoundRect(r, 2 * d, 2 * d, p);
        r.set(cx - 4 * d, cy - 8 * d, cx + 4 * d, cy);
        cv.drawArc(r, 180, 180, false, p);
      } else if (kind == Field.ICON_MAIL) {
        r.set(cx - 7 * d, cy - 5 * d, cx + 7 * d, cy + 5 * d);
        cv.drawRoundRect(r, 1.8f * d, 1.8f * d, p);
        path.reset();
        path.moveTo(cx - 6.3f * d, cy - 3.3f * d);
        path.lineTo(cx, cy + 1.6f * d);
        path.lineTo(cx + 6.3f * d, cy - 3.3f * d);
        cv.drawPath(path, p);
      } else {
        p.setStyle(Paint.Style.FILL);
        p.setTextSize(16 * d);
        p.setTypeface(Typeface.create("sans-serif", Typeface.BOLD));
        cv.drawText("@", cx - p.measureText("@") / 2f, cy + 5.5f * d, p);
      }
    }
  }

  /** Kartu kaca: isi gelap tembus pandang, kilau diagonal, dan tepi bercahaya */
  static class GlassCard extends LinearLayout {
    private final Paint base = new Paint(Paint.ANTI_ALIAS_FLAG), fill = new Paint(Paint.ANTI_ALIAS_FLAG), edge = new Paint(Paint.ANTI_ALIAS_FLAG), sheen = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path clip = new Path(), band = new Path();
    private final RectF r = new RectF();
    private final float d, rad;

    GlassCard(Context c) {
      super(c);
      d = c.getResources().getDisplayMetrics().density;
      rad = 24 * d;
      setWillNotDraw(false);
      base.setColor(0x9006100D);
      edge.setStyle(Paint.Style.STROKE);
      edge.setStrokeWidth(Math.max(1f, d));
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
      r.set(d * 0.5f, d * 0.5f, w - d * 0.5f, h - d * 0.5f);
      clip.reset();
      clip.addRoundRect(r, rad, rad, Path.Direction.CW);
      fill.setShader(new LinearGradient(0, 0, w, h, 0x2CFFFFFF, 0x0AFFFFFF, Shader.TileMode.CLAMP));
      edge.setShader(new LinearGradient(0, 0, w, h, new int[] { 0x80FFFFFF, 0x18FFFFFF, 0x553DF2B6 }, new float[] { 0f, 0.55f, 1f }, Shader.TileMode.CLAMP));
      band.reset();
      band.moveTo(w * 0.35f, 0);
      band.lineTo(w, 0);
      band.lineTo(w, h * 0.55f);
      band.close();
      sheen.setShader(new LinearGradient(w, 0, w * 0.55f, h * 0.35f, 0x26FFFFFF, 0x00FFFFFF, Shader.TileMode.CLAMP));
    }

    @Override protected void onDraw(Canvas cv) {
      cv.drawRoundRect(r, rad, rad, base);
      cv.drawRoundRect(r, rad, rad, fill);
      cv.save();
      cv.clipPath(clip);
      cv.drawPath(band, sheen);
      cv.restore();
      cv.drawRoundRect(r, rad, rad, edge);
    }
  }

  /** Latar: kaca gelap berembun penuh tetesan air + cahaya mint yang menyala bersama lampu */
  static class BgView extends View {
    private final Paint bmpP = new Paint(Paint.FILTER_BITMAP_FLAG), glowP = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF dst = new RectF();
    private final float d;
    private Bitmap tex;
    private float lit, energy;

    BgView(Context c, boolean still) {
      super(c);
      d = c.getResources().getDisplayMetrics().density;
    }

    void setLit(float v) { lit = v; invalidate(); }

    void pulse(float v) { energy = Math.min(1f, energy + v); invalidate(); }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
      if (w <= 0 || h <= 0) return;
      float sc = 0.5f;
      int bw = Math.max(1, (int) (w * sc)), bh = Math.max(1, (int) (h * sc));
      tex = Bitmap.createBitmap(bw, bh, Bitmap.Config.ARGB_8888);
      Canvas c = new Canvas(tex);
      Paint q = new Paint(Paint.ANTI_ALIAS_FLAG);
      q.setShader(new LinearGradient(0, 0, 0, bh, 0xFF202325, 0xFF0B0C0D, Shader.TileMode.CLAMP));
      c.drawRect(0, 0, bw, bh, q);
      Random rnd = new Random(11);
      RectF hl = new RectF();
      int n = (int) ((w / d) * (h / d) / 1100f);
      for (int i = 0; i < n; i++) {
        float u = rnd.nextFloat(), rr = (3f + 11f * u * u) * d * sc, x = rnd.nextFloat() * bw, y = rnd.nextFloat() * bh;
        q.setStyle(Paint.Style.FILL);
        q.setShader(new RadialGradient(x + rr * 0.3f, y + rr * 0.35f, rr * 1.15f, new int[] { 0xFF060707, 0xFF121415, 0xFF4A4F52 }, new float[] { 0f, 0.62f, 1f }, Shader.TileMode.CLAMP));
        c.drawCircle(x, y, rr, q);
        q.setShader(null);
        q.setStyle(Paint.Style.STROKE);
        q.setStrokeWidth(Math.max(1f, rr * 0.08f));
        q.setColor(0x33FFFFFF);
        c.drawCircle(x, y, rr, q);
        q.setStyle(Paint.Style.FILL);
        q.setColor(0xB0FFFFFF);
        hl.set(x - rr * 0.55f, y - rr * 0.6f, x - rr * 0.15f, y - rr * 0.3f);
        c.drawOval(hl, q);
      }
      q.setStyle(Paint.Style.FILL);
      q.setShader(new RadialGradient(bw / 2f, bh * 0.42f, Math.max(bw, bh) * 0.75f, new int[] { 0x00000000, 0x00000000, 0xE6000000 }, new float[] { 0f, 0.45f, 1f }, Shader.TileMode.CLAMP));
      c.drawRect(0, 0, bw, bh, q);
      glowP.setShader(new RadialGradient(w * 0.5f, h * 0.13f, w * 1.05f, new int[] { 0x703DF2B6, 0x1E3DF2B6, 0x003DF2B6 }, new float[] { 0f, 0.5f, 1f }, Shader.TileMode.CLAMP));
    }

    @Override protected void onDraw(Canvas cv) {
      int w = getWidth(), h = getHeight();
      if (tex != null) { dst.set(0, 0, w, h); cv.drawBitmap(tex, null, dst, bmpP); }
      else cv.drawColor(0xFF0B0C0D);
      float g = Math.min(1f, lit * 0.9f + energy * 0.35f);
      if (g > 0.01f) { glowP.setAlpha((int) (255 * g)); cv.drawRect(0, 0, w, h, glowP); }
      energy *= 0.92f;
      if (energy > 0.01f) postInvalidateOnAnimation();
    }
  }

  /**
   * Panggung atas: lampu gantung yang berayun, kerucut cahaya mint, dan maskot robot.
   * Ketuk lampu / kabelnya untuk menyalakan atau mematikan cahaya.
   */
  static class StageView extends View {
    static final int IDLE = 0, WATCH = 1, HIDE = 2, HAPPY = 3, SAD = 4;
    private final float d;
    private final boolean still;
    private final BgView bg;
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG), sp = new Paint(Paint.ANTI_ALIAS_FLAG), gp = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final RectF r = new RectF();
    private final long t0 = System.nanoTime();
    private Shader coneSh, shadeSh, bulbSh, headSh, floorSh;
    private float lit, swing, pull, eyeX, eyeY, hideAmt, nud, gazeX;
    private int mood = IDLE, over = IDLE, inset;
    private long overUntil, nextBlink = 2200, blinkAt = -1000;
    private boolean on;
    private ValueAnimator litA, swingA, pullA, nudA;

    StageView(Context c, boolean still, BgView bg) {
      super(c);
      this.still = still;
      this.bg = bg;
      d = c.getResources().getDisplayMetrics().density;
      setContentDescription("Lampu. Ketuk untuk menyalakan atau mematikan cahaya.");
    }

    void setTopInset(int px) { if (px != inset) { inset = px; requestLayout(); } }

    void setMood(int m) { mood = m; invalidate(); }

    private long nowMs() { return (System.nanoTime() - t0) / 1000000L; }

    void happy() { over = HAPPY; overUntil = Long.MAX_VALUE; nudge(); invalidate(); }

    void sad() { over = SAD; overUntil = nowMs() + 1500; nudge(); invalidate(); }

    /** tiap ketikan: robot melonjak kecil dan melirik sesuai panjang teks */
    void typed(int len) {
      gazeX = Math.max(-1f, Math.min(1f, -0.9f + (len % 28) / 28f * 1.8f));
      nudge();
    }

    void nudge() {
      if (still || (nudA != null && nudA.isRunning())) return;
      nudA = ValueAnimator.ofFloat(0f, 1f, 0f);
      nudA.setDuration(240);
      nudA.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) { nud = (Float) a.getAnimatedValue(); }
      });
      nudA.start();
    }

    void lightOn(boolean flicker) { setLight(true, flicker); }

    private void setLight(boolean to, boolean flicker) {
      on = to;
      if (litA != null) litA.cancel();
      if (still) { lit = to ? 1f : 0f; sync(); return; }
      litA = to ? (flicker ? ValueAnimator.ofFloat(lit, 0.55f, 0.1f, 0.9f, 0.3f, 1f) : ValueAnimator.ofFloat(lit, 1f)) : ValueAnimator.ofFloat(lit, 0f);
      litA.setDuration(to ? 900 : 220);
      litA.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) { lit = (Float) a.getAnimatedValue(); sync(); }
      });
      litA.start();
    }

    private void sync() { if (bg != null) bg.setLit(lit); invalidate(); }

    void pullCord() {
      try { performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP); } catch (Exception e) { /* tidak penting */ }
      setLight(!on, true);
      if (still) return;
      if (pullA != null) pullA.cancel();
      pullA = ValueAnimator.ofFloat(0f, 1f, 0f);
      pullA.setDuration(420);
      pullA.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) { pull = (Float) a.getAnimatedValue(); }
      });
      pullA.start();
      if (swingA != null) swingA.cancel();
      swingA = ValueAnimator.ofFloat(0f, 1f);
      swingA.setDuration(1900);
      swingA.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) {
          float t = (Float) a.getAnimatedValue();
          swing = 7f * (float) Math.exp(-3.2f * t) * (float) Math.sin(t * Math.PI * 7);
        }
      });
      swingA.start();
    }

    @Override protected void onDetachedFromWindow() {
      if (litA != null) litA.cancel();
      if (swingA != null) swingA.cancel();
      if (pullA != null) pullA.cancel();
      if (nudA != null) nudA.cancel();
      super.onDetachedFromWindow();
    }

    @Override protected void onMeasure(int wSpec, int hSpec) {
      setMeasuredDimension(MeasureSpec.getSize(wSpec), (int) (262 * d) + inset);
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
      int a = e.getActionMasked();
      if (a == MotionEvent.ACTION_DOWN) return Math.abs(e.getX() - getWidth() / 2f) < 70 * d && e.getY() < shadeBot() + 70 * d;
      if (a == MotionEvent.ACTION_UP) { performClick(); pullCord(); }
      return true;
    }

    @Override public boolean performClick() { return super.performClick(); }

    private float lampTop() { return inset + 22 * d; }

    private float shadeBot() { return lampTop() + 38 * d; }

    private static int fa(int c, float f) { return (((int) ((c >>> 24) * Math.max(0f, Math.min(1f, f)))) << 24) | (c & 0xFFFFFF); }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
      float cx = w / 2f, sb = shadeBot(), bw = 92 * d;
      coneSh = new LinearGradient(0, sb, 0, h, new int[] { 0xB03DF2B6, 0x503DF2B6, 0x003DF2B6 }, new float[] { 0f, 0.55f, 1f }, Shader.TileMode.CLAMP);
      shadeSh = new LinearGradient(cx - bw / 2, 0, cx + bw / 2, 0, new int[] { 0xFF15181A, 0xFF3C4245, 0xFF111314 }, new float[] { 0f, 0.35f, 1f }, Shader.TileMode.CLAMP);
      bulbSh = new RadialGradient(0, 0, 70 * d, 0x993DF2B6, 0x003DF2B6, Shader.TileMode.CLAMP);
      headSh = new RadialGradient(0, 0, 60 * d, 0x553DF2B6, 0x003DF2B6, Shader.TileMode.CLAMP);
      floorSh = new RadialGradient(0, 0, 60 * d, 0x883DF2B6, 0x003DF2B6, Shader.TileMode.CLAMP);
    }

    @Override protected void onDraw(Canvas cv) {
      int w = getWidth(), h = getHeight();
      float cx = w / 2f, lt = lampTop(), sb = shadeBot(), bw = 92 * d, tw = 22 * d, L = lit;
      float half = Math.min(w * 0.46f, 150 * d);
      long now = nowMs();
      float tt = still ? 0f : now;

      // ---- lampu + kerucut cahaya (ikut berayun dari titik gantung di tepi atas)
      cv.save();
      cv.rotate(swing, cx, 0);
      p.setShader(null);
      p.setStyle(Paint.Style.STROKE);
      p.setStrokeWidth(2 * d);
      p.setColor(0xFF2A2D2F);
      cv.drawLine(cx, 0, cx, lt - 6 * d, p);
      if (L > 0.01f) {
        path.reset();
        path.moveTo(cx - bw * 0.42f, sb);
        path.lineTo(cx + bw * 0.42f, sb);
        path.lineTo(cx + half, h);
        path.lineTo(cx - half, h);
        path.close();
        sp.setStyle(Paint.Style.FILL);
        sp.setShader(coneSh);
        sp.setAlpha((int) (255 * Math.min(1f, L)));
        cv.drawPath(path, sp);
      }
      p.setStyle(Paint.Style.FILL);
      p.setColor(0xFF1A1C1D);
      r.set(cx - 6 * d, lt - 9 * d, cx + 6 * d, lt + 2 * d);
      cv.drawRoundRect(r, 3 * d, 3 * d, p);
      path.reset();
      path.moveTo(cx - tw / 2, lt);
      path.lineTo(cx + tw / 2, lt);
      path.lineTo(cx + bw / 2, sb);
      path.lineTo(cx - bw / 2, sb);
      path.close();
      p.setShader(shadeSh);
      cv.drawPath(path, p);
      p.setShader(null);
      r.set(cx - bw / 2, sb - 4 * d, cx + bw / 2, sb + 4 * d);
      p.setColor(mix(0xFF262B2D, 0xFF8CFFD9, L));
      cv.drawOval(r, p);
      if (L > 0.01f) {
        cv.save();
        cv.translate(cx, sb + 4 * d);
        gp.setShader(bulbSh);
        gp.setAlpha((int) (255 * Math.min(1f, L)));
        cv.drawCircle(0, 0, 70 * d, gp);
        cv.restore();
      }
      p.setColor(mix(0xFF343A3B, 0xFFEFFFF9, L));
      cv.drawCircle(cx, sb + 3 * d, 6 * d, p);
      // kabel tarik di sisi kap lampu
      float px = cx + bw / 2 * 0.62f, py = sb - 2 * d, plen = 44 * d + pull * 18 * d;
      p.setStyle(Paint.Style.STROKE);
      p.setStrokeWidth(1.5f * d);
      p.setColor(0xFF6B7573);
      cv.drawLine(px, py, px, py + plen, p);
      p.setStyle(Paint.Style.FILL);
      p.setColor(mix(0xFF5A6462, G, L));
      cv.drawCircle(px, py + plen + 4 * d, 4 * d, p);
      cv.restore();

      // ---- debu cahaya yang melayang di dalam kerucut
      if (L > 0.05f && !still) {
        sp.setShader(null);
        sp.setStyle(Paint.Style.FILL);
        for (int i = 0; i < 16; i++) {
          float f = ((tt / 11000f) + i / 16f) % 1f, g = 1f - f;
          float yy = sb + g * (h - sb), hw = bw * 0.42f + (half - bw * 0.42f) * g;
          float xx = cx + (float) Math.sin(i * 12.9898) * hw * 0.8f + (float) Math.sin(tt / 1600f + i) * 4 * d;
          sp.setColor(0xFFCFFFEF);
          sp.setAlpha((int) (150 * L * Math.sin(Math.PI * f)));
          cv.drawCircle(xx, yy, (0.9f + (i % 3) * 0.45f) * d, sp);
        }
      }

      // ---- robot
      float ra = (float) Math.pow(Math.min(1f, L), 1.3);
      if (ra > 0.01f) {
        float headR = 36 * d, baseY = h - 66 * d;
        float cy = baseY + (still ? 0f : (float) Math.sin(tt / 650f) * 3 * d) - nud * 10 * d;
        int m = now < overUntil ? over : mood;

        float tx, ty;
        if (m == WATCH) { tx = gazeX; ty = 0.85f; }
        else if (m == HAPPY) { tx = 0f; ty = -0.15f; }
        else if (m == SAD) { tx = 0f; ty = 0.75f; }
        else { tx = (float) Math.sin(tt / 1900f) * 0.8f; ty = (float) Math.sin(tt / 2700f) * 0.35f; }
        eyeX += (tx - eyeX) * 0.16f;
        eyeY += (ty - eyeY) * 0.16f;
        hideAmt += ((m == HIDE ? 1f : 0f) - hideAmt) * 0.25f;
        if (!still && now >= nextBlink) { blinkAt = now; nextBlink = now + 2200 + (long) (Math.random() * 2800); }
        float bl = (now - blinkAt) < 180 ? (float) Math.sin(Math.PI * (now - blinkAt) / 180f) : 0f;
        float closed = Math.max(bl, hideAmt);

        // cahaya lantai + aura kepala
        cv.save();
        cv.translate(cx, baseY + headR + 10 * d);
        cv.scale(1f, 0.16f);
        gp.setShader(floorSh);
        gp.setAlpha((int) (255 * ra));
        cv.drawCircle(0, 0, 60 * d, gp);
        cv.restore();
        cv.save();
        cv.translate(cx, cy);
        gp.setShader(headSh);
        gp.setAlpha((int) (255 * ra));
        cv.drawCircle(0, 0, 60 * d, gp);
        cv.restore();

        p.setShader(null);
        p.setStyle(Paint.Style.FILL);
        p.setColor(fa(0xFF1C9B77, ra));   // headphone
        r.set(cx - headR - 9 * d, cy - 12 * d, cx - headR + 3 * d, cy + 14 * d);
        cv.drawRoundRect(r, 5 * d, 5 * d, p);
        r.set(cx + headR - 3 * d, cy - 12 * d, cx + headR + 9 * d, cy + 14 * d);
        cv.drawRoundRect(r, 5 * d, 5 * d, p);
        p.setColor(fa(0xFF35E6B0, ra));   // cincin kepala
        cv.drawCircle(cx, cy, headR, p);
        p.setColor(fa(0xFF0E1F1B, ra));   // layar wajah
        cv.drawCircle(cx, cy, headR - 3.5f * d, p);
        p.setColor(fa(0x99163830, ra));
        cv.drawCircle(cx - 4 * d, cy - 6 * d, headR - 10 * d, p);

        for (int s = -1; s <= 1; s += 2) {
          float ex = cx + s * 12 * d, ey = cy - 4 * d;
          if (m == HAPPY || closed > 0.65f) {
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(2.2f * d);
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setColor(fa(0xFFE8FFF7, ra));
            if (m == HAPPY) { r.set(ex - 6 * d, ey - 4 * d, ex + 6 * d, ey + 8 * d); cv.drawArc(r, 180, 180, false, p); }
            else { r.set(ex - 6 * d, ey - 8 * d, ex + 6 * d, ey + 4 * d); cv.drawArc(r, 0, 180, false, p); }
            p.setStyle(Paint.Style.FILL);
          } else {
            float ry = 7.5f * d * (1f - 0.92f * closed);
            p.setColor(fa(0xFFF2FFFA, ra));
            r.set(ex - 7.5f * d, ey - ry, ex + 7.5f * d, ey + ry);
            cv.drawOval(r, p);
            if (closed < 0.5f) {
              p.setColor(fa(0xFF0A1512, ra));
              cv.drawCircle(ex + eyeX * 2.6f * d, ey + eyeY * 2.6f * d, 3.4f * d * (1f - closed), p);
            }
          }
        }

        p.setColor(fa(0xFFE8FFF7, ra));
        if (m == HAPPY) {
          r.set(cx - 10 * d, cy + 5 * d, cx + 10 * d, cy + 21 * d);
          cv.drawArc(r, 0, 180, true, p);
        } else {
          p.setStyle(Paint.Style.STROKE);
          p.setStrokeWidth(2.2f * d);
          p.setStrokeCap(Paint.Cap.ROUND);
          if (m == SAD) { r.set(cx - 6 * d, cy + 14 * d, cx + 6 * d, cy + 24 * d); cv.drawArc(r, 180, 180, false, p); }
          else { r.set(cx - 8 * d, cy + 6 * d, cx + 8 * d, cy + 17 * d); cv.drawArc(r, 20, 140, false, p); }
          p.setStyle(Paint.Style.FILL);
        }
      }
      if (!still) postInvalidateOnAnimation();
    }
  }

  /** Ikon mata: berkedip saat diketuk, garis coret menyapu masuk/keluar */
  static class EyeView extends View {
    private final Paint line = new Paint(Paint.ANTI_ALIAS_FLAG), fill = new Paint(Paint.ANTI_ALIAS_FLAG), halo = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final android.graphics.Path path = new android.graphics.Path();
    private final float d;
    private float slash, blink;
    private ValueAnimator an;

    EyeView(Context c) {
      super(c);
      d = c.getResources().getDisplayMetrics().density;
      line.setStyle(Paint.Style.STROKE);
      line.setStrokeWidth(2f * d);
      line.setStrokeCap(Paint.Cap.ROUND);
      line.setStrokeJoin(Paint.Join.ROUND);
      line.setColor(0xFF3DF2B6);
      fill.setStyle(Paint.Style.FILL);
      fill.setColor(0xFF3DF2B6);
      halo.setStyle(Paint.Style.STROKE);
      halo.setStrokeWidth(5.5f * d);
      halo.setStrokeCap(Paint.Cap.ROUND);
      halo.setColor(0xFF0B1512);
      setClickable(true);
      setFocusable(true);
    }

    void setShown(boolean shown, boolean animate) {
      if (an != null) an.cancel();
      final float from = slash, to = shown ? 1f : 0f;
      if (!animate) { slash = to; blink = 0f; invalidate(); return; }
      an = ValueAnimator.ofFloat(0f, 1f);
      an.setDuration(440);
      an.setInterpolator(new android.view.animation.DecelerateInterpolator(1.4f));
      an.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) {
          float p = a.getAnimatedFraction();
          slash = from + (to - from) * (Float) a.getAnimatedValue();
          blink = (float) Math.sin(Math.PI * Math.min(1f, p * 1.6f));
          invalidate();
        }
      });
      an.start();
    }

    @Override protected void onDraw(Canvas cv) {
      float cx = getWidth() / 2f, cy = getHeight() / 2f;
      float hw = 11f * d, hh = 6.6f * d * (1f - 0.88f * blink);
      path.reset();
      path.moveTo(cx - hw, cy);
      path.quadTo(cx, cy - 2f * hh, cx + hw, cy);
      path.quadTo(cx, cy + 2f * hh, cx - hw, cy);
      cv.drawPath(path, line);
      cv.drawCircle(cx, cy, 3.1f * d * (1f - 0.9f * blink), fill);
      if (slash > 0.01f) {
        float x0 = cx - 9f * d, y0 = cy - 9f * d, len = 18f * d * slash;
        cv.drawLine(x0, y0, x0 + len, y0 + len, halo);
        cv.drawLine(x0, y0, x0 + len, y0 + len, line);
      }
    }
  }

}

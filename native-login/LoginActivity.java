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

/**
 * Login native LNMusic (Masuk / Daftar) memakai akun Supabase yang sama dengan LNChat.
 * Menjadi activity peluncur: kalau sesi sudah ada, langsung diteruskan ke MainActivity tanpa menampilkan apa pun.
 * Sesi disimpan lewat NativeAuthPlugin lalu dipasang ke localStorage WebView oleh ln-auth.js (hasil patch-nativelogin.py).
 */
public class LoginActivity extends Activity {
  static final String EXTRA_LOGGED_OUT = "ln_logged_out";
  private static final String HOME = "https://lnmusic.web.id";
  private static final int G = 0xFF22D36A, ERR = 0xFFFB7185, MUTED = 0xFF8DA196, SUBC = 0xFFA9BCB0, HINTC = 0xFF7F9187, LINE = 0x0022D36A, ACT = 0xFF04210F;
  private static final PathInterpolator EASE = new PathInterpolator(0.2f, 0.9f, 0.25f, 1f);
  private static final int ID_NAME = 0x4C4E0001, ID_USER = 0x4C4E0002, ID_MAIL = 0x4C4E0003, ID_PASS = 0x4C4E0004;

  private final Handler ui = new Handler(Looper.getMainLooper());
  private final ExecutorService ex = Executors.newFixedThreadPool(2);
  private volatile boolean dead;
  private boolean busy, up = false, passShown;
  private volatile Cfg cfg;
  private int seqU, seqN;
  private Runnable timerU, timerN;
  private ValueAnimator expandAnim;
  private View formLogo;
  private long lastNudge;
  private Runnable shineRun;

  private BgView bg;
  private ScrollView scroll;
  private FrameLayout content, tabs, btn;
  private LinearLayout card, upBox;
  private TextView title, tabIn, tabUp, msg, hintName, hintUser, btnLabel, btnBusyTxt, btnOk;
  private EyeView eye;
  private View indicator;
  private ProgressBar spinner;
  private LinearLayout btnBusy;
  private Field fName, fUser, fMail, fPass;
  private FrameLayout landing;
  private LinearLayout landBottom;
  private TextView landTag;
  private boolean onLanding = true;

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
    w.setBackgroundDrawable(new ColorDrawable(0xFF050507));
    w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    WindowCompat.getInsetsController(w, w.getDecorView()).setAppearanceLightStatusBars(false);
    WindowCompat.getInsetsController(w, w.getDecorView()).setAppearanceLightNavigationBars(false);

    String[] c = NativeAuthPlugin.loadCfg(this);
    if (c != null) cfg = new Cfg(c[0], c[1]);
    prefetchCfg();

    setContentView(buildUi());
    setMode(false, true);
    if (getIntent() != null && getIntent().getBooleanExtra(EXTRA_LOGGED_OUT, false)) { landTag.setText("Kamu sudah keluar."); landTag.setVisibility(View.VISIBLE); }
    showLanding(true);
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

    content = new FrameLayout(this);
    scroll.addView(content, new FrameLayout.LayoutParams(-1, -2));

    final int cardW = Math.min(dp(400), getResources().getDisplayMetrics().widthPixels - dp(40));
    card = new LinearLayout(this);
    card.setOrientation(LinearLayout.VERTICAL);
    card.setPadding(dp(8), dp(8), dp(8), dp(8));
    card.setClipChildren(false);
    card.setClipToPadding(false);   // tanpa ini kolom yang membesar saat fokus terpotong di tepi padding
    content.setClipChildren(false);
    FrameLayout.LayoutParams clp = new FrameLayout.LayoutParams(cardW, -2, Gravity.CENTER);
    content.addView(card, clp);

    // logo
    formLogo = logo(dp(64));
    card.addView(formLogo, lp(dp(64), dp(64), 0, 0, 0, dp(20)));

    title = text("Masuk", 34, Color.parseColor("#F4F4F6"), true);
    title.setLetterSpacing(-0.03f);
    card.addView(title, lp(-1, -2, 0, 0, 0, dp(22)));

    card.addView(buildTabs(), lp(-1, dp(48), 0, 0, 0, dp(18)));

    // kolom khusus Daftar (animasi buka/tutup)
    upBox = new LinearLayout(this);
    upBox.setOrientation(LinearLayout.VERTICAL);
    upBox.setClipChildren(false);
    fName = new Field(this, "Nama tampilan", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS | InputType.TYPE_TEXT_VARIATION_PERSON_NAME, false);
    fName.et.setId(ID_NAME);
    fName.et.setFilters(new InputFilter[] { new InputFilter.LengthFilter(40) });
    fName.et.setImeOptions(EditorInfo.IME_ACTION_NEXT);
    fUser = new Field(this, "Username", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS, false);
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
    upBox.addView(fName, lp(-1, dp(56), 0, 0, 0, dp(12)));
    upBox.addView(hintName, lp(-1, -2, dp(4), -dp(6), dp(4), dp(10)));
    upBox.addView(fUser, lp(-1, dp(56), 0, 0, 0, dp(12)));
    upBox.addView(hintUser, lp(-1, -2, dp(4), -dp(6), dp(4), dp(10)));
    card.addView(upBox, lp(-1, 0, 0, 0, 0, 0));

    fMail = new Field(this, "Email", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS, false);
    fMail.et.setId(ID_MAIL);
    fMail.et.setImeOptions(EditorInfo.IME_ACTION_NEXT);
    card.addView(fMail, lp(-1, dp(56), 0, 0, 0, dp(12)));

    fPass = new Field(this, "Kata sandi (min. 6 karakter)", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD, true);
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
    fPass.addView(eye, new FrameLayout.LayoutParams(dp(52), -1, Gravity.END | Gravity.CENTER_VERTICAL));
    card.addView(fPass, lp(-1, dp(56), 0, 0, 0, dp(12)));

    msg = text("", 13, ERR, false);
    msg.setLineSpacing(0, 1.2f);
    msg.setVisibility(View.GONE);
    msg.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
    card.addView(msg, lp(-1, -2, dp(2), dp(2), dp(2), dp(12)));

    card.addView(buildButton(), lp(-1, dp(54), 0, 0, 0, 0));


    // efek ketik pada equalizer + animasi kolom + gulir otomatis
    Field[] all = { fName, fUser, fMail, fPass };
    for (final Field f : all) {
      f.et.addTextChangedListener(new TextWatcher() {
        @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
        @Override public void onTextChanged(CharSequence s, int a, int b, int c) { bg.pulse(0.5f); nudgeLogo(); }
        @Override public void afterTextChanged(Editable s) { f.setBad(false); }
      });
      f.onFocus = new Runnable() { @Override public void run() { reveal(f); } };
    }
    fUser.et.addTextChangedListener(new SimpleWatcher() { @Override public void after() { live(true); } });
    fName.et.addTextChangedListener(new SimpleWatcher() { @Override public void after() { live(false); } });

    root.addView(buildLanding(), new FrameLayout.LayoutParams(-1, -1));
    scroll.setVisibility(View.GONE);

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
    int p = dp(20);
    scroll.setPadding(sb.left + p, sb.top + p, sb.right + p, Math.max(sb.bottom, ime.bottom) + p);
    if (landing != null) landing.setPadding(sb.left + p, sb.top + p, sb.right + p, sb.bottom + p);
  }

  private View buildTabs() {
    tabs = new FrameLayout(this);
    GradientDrawable tb = round(0x14FFFFFF, dp(18));
    tabs.setBackground(tb);
    tabs.setPadding(dp(4), dp(4), dp(4), dp(4));

    indicator = new View(this);
    GradientDrawable ib = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[] { 0xFF2EE77A, 0xFF17A34A });
    ib.setCornerRadius(dp(14));
    indicator.setBackground(ib);
    tabs.addView(indicator, new FrameLayout.LayoutParams(0, -1));

    LinearLayout row = new LinearLayout(this);
    row.setOrientation(LinearLayout.HORIZONTAL);
    tabIn = tabButton("Masuk");
    tabUp = tabButton("Daftar");
    row.addView(tabIn, new LinearLayout.LayoutParams(0, -1, 1f));
    row.addView(tabUp, new LinearLayout.LayoutParams(0, -1, 1f));
    tabs.addView(row, new FrameLayout.LayoutParams(-1, -1));
    tabIn.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { if (!busy) setMode(false, false); } });
    tabUp.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { if (!busy) setMode(true, false); } });

    tabs.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
      @Override public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
        int w = (r - l - tabs.getPaddingLeft() - tabs.getPaddingRight()) / 2;
        FrameLayout.LayoutParams ip = (FrameLayout.LayoutParams) indicator.getLayoutParams();
        if (ip.width != w) { ip.width = w; indicator.setLayoutParams(ip); }
        indicator.setTranslationX(up ? w : 0);
      }
    });
    return tabs;
  }

  private TextView tabButton(String t) {
    TextView b = text(t, 14, MUTED, true);
    b.setGravity(Gravity.CENTER);
    b.setClickable(true);
    b.setFocusable(true);
    return b;
  }

  private View buildButton() {
    btn = new FrameLayout(this);
    GradientDrawable bb = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[] { 0xFF2EE77A, 0xFF17A34A });
    bb.setCornerRadius(dp(16));
    btn.setBackground(bb);
    if (Build.VERSION.SDK_INT >= 21) { btn.setElevation(dp(6)); btn.setClipToOutline(true); }
    btn.setClickable(true);
    btn.setFocusable(true);

    View shine = new View(this);
    shine.setTag("shine");
    shine.setAlpha(0f);
    shine.setBackground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[] { 0x00FFFFFF, 0x55FFFFFF, 0x00FFFFFF }));
    btn.addView(shine, new FrameLayout.LayoutParams(dp(70), -1));

    btnLabel = text("Masuk", 16, 0xFF04210F, true);
    btnLabel.setGravity(Gravity.CENTER);
    btn.addView(btnLabel, new FrameLayout.LayoutParams(-1, -1));

    btnBusy = new LinearLayout(this);
    btnBusy.setOrientation(LinearLayout.HORIZONTAL);
    btnBusy.setGravity(Gravity.CENTER);
    spinner = new ProgressBar(this);
    spinner.setIndeterminate(true);
    spinner.getIndeterminateDrawable().setColorFilter(0xFF04210F, PorterDuff.Mode.SRC_IN);
    btnBusy.addView(spinner, new LinearLayout.LayoutParams(dp(20), dp(20)));
    btnBusyTxt = text("Memeriksa akun", 16, 0xFF04210F, true);
    btnBusyTxt.setPadding(dp(10), 0, 0, 0);
    btnBusy.addView(btnBusyTxt);
    btnBusy.setAlpha(0f);
    btnBusy.setTranslationY(dp(14));
    btn.addView(btnBusy, new FrameLayout.LayoutParams(-1, -1));

    btnOk = text("\u2713", 26, 0xFF04210F, true);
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

  // ======================================================= layar awal (Masuk / Daftar)
  /** Logo LNMusic asli (drawable ln_login_logo dari patch-nativelogin.py); cadangan: tanda equalizer lama. */
  private View logo(int px) {
    int id = getResources().getIdentifier("ln_login_logo", "drawable", getPackageName());
    if (id != 0) {
      ImageView iv = new ImageView(this);
      iv.setImageResource(id);
      iv.setScaleType(ImageView.ScaleType.FIT_CENTER);
      iv.setAdjustViewBounds(true);
      iv.setContentDescription("LNMusic");
      return iv;
    }
    return new MarkView(this, px / (float) dp(60));
  }

  private View buildLanding() {
    landing = new FrameLayout(this);
    int w = Math.min(dp(400), getResources().getDisplayMetrics().widthPixels - dp(48));

    LinearLayout center = new LinearLayout(this);
    center.setOrientation(LinearLayout.VERTICAL);
    center.setGravity(Gravity.CENTER_HORIZONTAL);
    final View mark = logo(dp(120));
    center.addView(mark, lp(dp(120), dp(120), 0, 0, 0, dp(22)));
    TextView name = text("LNMusic", 32, Color.WHITE, true);
    name.setLetterSpacing(-0.02f);
    center.addView(name, lp(-2, -2, 0, 0, 0, 0));
    // hanya muncul sesudah keluar akun; selebihnya layar awal tanpa teks tambahan
    landTag = text("", 14, SUBC, false);
    landTag.setGravity(Gravity.CENTER);
    landTag.setVisibility(View.GONE);
    center.addView(landTag, lp(-2, -2, dp(24), dp(10), dp(24), 0));
    FrameLayout.LayoutParams cl = new FrameLayout.LayoutParams(-1, -2, Gravity.CENTER);
    cl.bottomMargin = dp(96);
    landing.addView(center, cl);

    if (!reduceMotion()) {
      mark.animate().cancel();
      ObjectAnimator sx = ObjectAnimator.ofFloat(mark, View.SCALE_X, 1f, 1.045f);
      ObjectAnimator sy = ObjectAnimator.ofFloat(mark, View.SCALE_Y, 1f, 1.045f);
      for (ObjectAnimator o : new ObjectAnimator[] { sx, sy }) {
        o.setDuration(2600);
        o.setRepeatCount(ValueAnimator.INFINITE);
        o.setRepeatMode(ValueAnimator.REVERSE);
        o.setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator());
        o.start();
      }
    }

    landBottom = new LinearLayout(this);
    landBottom.setOrientation(LinearLayout.VERTICAL);
    TextView in = pill("Masuk", true);
    in.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openForm(false); } });
    TextView up2 = pill("Daftar", false);
    up2.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openForm(true); } });
    landBottom.addView(in, lp(-1, dp(56), 0, 0, 0, dp(12)));
    landBottom.addView(up2, lp(-1, dp(56), 0, 0, 0, dp(12)));
    landing.addView(landBottom, new FrameLayout.LayoutParams(w, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));
    return landing;
  }

  private TextView pill(String t, boolean primary) {
    TextView b = text(t, 16, primary ? 0xFF04210F : Color.WHITE, true);
    b.setGravity(Gravity.CENTER);
    GradientDrawable g;
    if (primary) {
      g = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[] { 0xFF2EE77A, 0xFF17A34A });
    } else {
      g = new GradientDrawable();
      g.setColor(0x0DFFFFFF);
      g.setStroke(Math.max(1, dp(1)), 0x4022D36A);
    }
    g.setCornerRadius(dp(28));
    b.setBackground(g);
    b.setClickable(true);
    b.setFocusable(true);
    b.setOnTouchListener(new View.OnTouchListener() {
      @Override public boolean onTouch(View v, MotionEvent e) {
        int a = e.getActionMasked();
        if (a == MotionEvent.ACTION_DOWN) v.animate().scaleX(0.98f).scaleY(0.98f).setDuration(90).start();
        else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL) v.animate().scaleX(1f).scaleY(1f).setDuration(160).start();
        return false;
      }
    });
    return b;
  }

  private void showLanding(boolean first) {
    onLanding = true;
    landing.animate().cancel();
    landing.setVisibility(View.VISIBLE);
    landing.setAlpha(0f);
    landing.setTranslationY(first ? dp(20) : -dp(16));
    boolean rm = reduceMotion();
    landing.animate().alpha(1f).translationY(0).setStartDelay(rm ? 0 : (first ? 80 : 120)).setDuration(rm ? 0 : (first ? 600 : 350)).setInterpolator(EASE).start();
    if (!first) {
      card.animate().cancel();
      card.animate().alpha(0f).setStartDelay(0).setDuration(rm ? 0 : 180).setInterpolator(new android.view.animation.DecelerateInterpolator()).withEndAction(new Runnable() {
        @Override public void run() { if (onLanding) scroll.setVisibility(View.GONE); }
      }).start();
    }
  }

  private void openForm(boolean toUp) {
    onLanding = false;
    setMode(toUp, true);
    scroll.setVisibility(View.VISIBLE);
    enter();
    landing.animate().cancel();
    landing.animate().alpha(0f).translationY(-dp(16)).setStartDelay(0).setDuration(reduceMotion() ? 0 : 250).setInterpolator(new android.view.animation.DecelerateInterpolator()).withEndAction(new Runnable() {
      @Override public void run() { if (!onLanding) landing.setVisibility(View.GONE); }
    }).start();
  }

  @Override
  public void onBackPressed() {
    if (!onLanding && !busy && landing != null) { hideKeyboard(); showLanding(false); return; }
    super.onBackPressed();
  }

  private void enter() {
    card.animate().cancel();
    card.setAlpha(1f);
    card.setTranslationY(0f);
    card.setScaleX(1f);
    card.setScaleY(1f);
    boolean rm = reduceMotion();
    int n = card.getChildCount();
    for (int i = 0; i < n; i++) {
      View v = card.getChildAt(i);
      v.animate().cancel();
      if (rm) { v.setAlpha(1f); v.setTranslationY(0f); continue; }
      v.setAlpha(0f);
      v.setTranslationY(dp(34));
      long delay = 90L + i * 70L;
      v.animate().alpha(1f).translationY(0f).setStartDelay(delay).setDuration(620).setInterpolator(new android.view.animation.OvershootInterpolator(1.05f)).start();
    }
    if (!rm && formLogo != null) {
      formLogo.setRotation(-14f);
      formLogo.animate().rotation(0f).setStartDelay(160).setDuration(700).setInterpolator(new android.view.animation.OvershootInterpolator(2.4f)).start();
    }
    startShine();
  }

  /** logo melonjak kecil tiap ada ketikan (dibatasi supaya tidak berisik) */
  private void nudgeLogo() {
    if (formLogo == null || reduceMotion()) return;
    long now = System.currentTimeMillis();
    if (now - lastNudge < 140) return;
    lastNudge = now;
    formLogo.animate().cancel();
    formLogo.setRotation(0f);
    formLogo.setScaleX(1.14f);
    formLogo.setScaleY(1.14f);
    formLogo.animate().scaleX(1f).scaleY(1f).setStartDelay(0).setDuration(320).setInterpolator(new android.view.animation.OvershootInterpolator(2.8f)).start();
  }

  /** kilau tipis menyapu tombol tiap beberapa detik, hanya saat form tampil dan tidak sibuk */
  private void startShine() {
    if (reduceMotion() || btn == null) return;
    if (shineRun != null) ui.removeCallbacks(shineRun);
    shineRun = new Runnable() {
      @Override public void run() {
        if (dead || onLanding) return;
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
    tabs.requestLayout();
    if (!init) indicator.animate().translationX(up ? indicator.getWidth() : 0).setDuration(460).setInterpolator(new android.view.animation.OvershootInterpolator(1.15f)).start();
    else indicator.setTranslationX(up ? indicator.getWidth() : 0);
    ObjectAnimator.ofArgb(tabIn, "textColor", init ? MUTED : (up ? ACT : MUTED), up ? MUTED : ACT).setDuration(init ? 0 : 250).start();
    ObjectAnimator.ofArgb(tabUp, "textColor", init ? MUTED : (up ? MUTED : ACT), up ? ACT : MUTED).setDuration(init ? 0 : 250).start();
    swap(title, up ? "Buat akun" : "Masuk", init);
    btnLabel.setText(up ? "Buat akun" : "Masuk");
    btnBusyTxt.setText(up ? "Membuat akun" : "Memeriksa akun");
    fName.et.setEnabled(up);
    fUser.et.setEnabled(up);
    hint(hintName, "", 0);
    hint(hintUser, "", 0);
    say("", false);
    expand(upBox, up, !init);
    if (!init) { bump(fMail, 40); bump(fPass, 100); bump(btn, 160); }
    if (Build.VERSION.SDK_INT >= 26) {
      fMail.et.setAutofillHints(up ? new String[] { View.AUTOFILL_HINT_EMAIL_ADDRESS } : new String[] { View.AUTOFILL_HINT_EMAIL_ADDRESS, View.AUTOFILL_HINT_USERNAME });
      fPass.et.setAutofillHints(up ? "newPassword" : View.AUTOFILL_HINT_PASSWORD);
      fUser.et.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
      fName.et.setAutofillHints(View.AUTOFILL_HINT_NAME);
    }
    if (up) { live(true); live(false); }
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
    int w = Math.min(dp(400), getResources().getDisplayMetrics().widthPixels - dp(40)) - dp(16);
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
        if (!reduceMotion()) {
          card.animate().cancel();
          card.animate().alpha(0f).translationY(-dp(18)).scaleX(1.03f).scaleY(1.03f).setStartDelay(380).setDuration(260).setInterpolator(new android.view.animation.AccelerateInterpolator()).start();
        }
        ui.postDelayed(new Runnable() { @Override public void run() { showGreeting(head, name); } }, reduceMotion() ? 0 : 560);
        try { if (Build.VERSION.SDK_INT >= 26) getSystemService(android.view.autofill.AutofillManager.class).commit(); } catch (Exception e) { /* tidak penting */ }
        ui.postDelayed(new Runnable() { @Override public void run() { goMain(); } }, reduceMotion() ? 900 : 2000);
      }
    });
  }

  /** Sapaan "Welcome (nama)" / "Welcome back (nama)" di tengah layar; web melanjutkannya di penutup sampai Chat siap. */
  private void showGreeting(String head, String name) {
    if (dead || landing == null || !(landing.getParent() instanceof ViewGroup)) return;
    ViewGroup root = (ViewGroup) landing.getParent();
    LinearLayout g = new LinearLayout(this);
    g.setOrientation(LinearLayout.VERTICAL);
    g.setGravity(Gravity.CENTER);
    g.setPadding(dp(28), 0, dp(28), 0);
    TextView h = text(head, 18, SUBC, false);
    h.setGravity(Gravity.CENTER);
    g.addView(h, lp(-2, -2, 0, 0, 0, dp(8)));
    if (!name.isEmpty()) {
      TextView n = text(name, 30, Color.WHITE, true);
      n.setGravity(Gravity.CENTER);
      n.setMaxLines(2);
      n.setEllipsize(TextUtils.TruncateAt.END);
      n.setLetterSpacing(-0.02f);
      g.addView(n, lp(-2, -2, 0, 0, 0, 0));
    }
    root.addView(g, new FrameLayout.LayoutParams(-1, -1));
    boolean rm = reduceMotion();
    g.setAlpha(rm ? 1f : 0f);
    g.setTranslationY(rm ? 0f : dp(14));
    if (!rm) g.animate().alpha(1f).translationY(0f).setStartDelay(0).setDuration(520).setInterpolator(EASE).start();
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

  private Cfg fetchCfg() throws Exception {
    Resp r = http("GET", HOME + "/api/chat-config", null, null, null);
    if (r.code / 100 != 2) throw new ApiErr("Server belum siap. Coba lagi sebentar lagi.");
    JSONObject j = new JSONObject(r.body);
    if (j.optString("url").isEmpty() || j.optString("key").isEmpty()) throw new ApiErr("Server belum siap. Coba lagi sebentar lagi.");
    return new Cfg(j.getString("url"), j.getString("key"));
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

  /** Kolom isian dengan label mengambang dan garis tepi beranimasi */
  static class Field extends FrameLayout {
    final EditText et;
    final TextView label;
    final GradientDrawable box;
    final float d;
    Runnable onFocus;
    private boolean focused, bad;
    private float target;
    private int stroke = LINE;
    private ValueAnimator labelAnim, strokeAnim;

    Field(Context c, String text, int inputType, boolean password) {
      super(c);
      d = c.getResources().getDisplayMetrics().density;
      box = new GradientDrawable();
      box.setColor(0x16FFFFFF);
      box.setCornerRadius(18 * d);
      box.setStroke(Math.max(1, (int) d), LINE);
      setBackground(box);

      et = new EditText(c);
      et.setBackground(null);
      et.setInputType(inputType);
      et.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));   // inputType sandi mengubah font jadi monospace
      et.setTextColor(Color.WHITE);
      et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
      et.setHighlightColor(0x5522D36A);
      et.setIncludeFontPadding(false);
      et.setPadding((int) (16 * d), (int) (22 * d), (int) ((password ? 72 : 16) * d), (int) (6 * d));
      addView(et, new LayoutParams(-1, -1));

      label = new TextView(c);
      label.setText(text);
      label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
      label.setTextColor(HINTC);
      label.setSingleLine(true);
      label.setEllipsize(TextUtils.TruncateAt.END);
      label.setIncludeFontPadding(false);
      label.setPivotX(0f);
      label.setPivotY(0f);
      LayoutParams lp = new LayoutParams(-1, -2);
      lp.leftMargin = (int) (16 * d);
      lp.rightMargin = (int) ((password ? 76 : 16) * d);
      lp.topMargin = (int) (18 * d);
      addView(label, lp);

      et.setOnFocusChangeListener(new OnFocusChangeListener() {
        @Override public void onFocusChange(View v, boolean f) {
          focused = f;
          Field.this.animate().cancel();
          Field.this.animate().scaleX(f ? 1.025f : 1f).scaleY(f ? 1.025f : 1f).setDuration(f ? 320 : 200)
            .setInterpolator(f ? new android.view.animation.OvershootInterpolator(2.2f) : new android.view.animation.DecelerateInterpolator()).start();
          label.setTextColor(f ? G : HINTC);
          paintStroke(true);
          updateLabel(true);
          if (f && onFocus != null) onFocus.run();
        }
      });
      et.addTextChangedListener(new TextWatcher() {
        @Override public void beforeTextChanged(CharSequence s, int a, int b, int c2) {}
        @Override public void onTextChanged(CharSequence s, int a, int b, int c2) {}
        @Override public void afterTextChanged(Editable s) { updateLabel(true); }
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

    private void updateLabel(boolean animate) {
      final float to = (focused || et.length() > 0) ? 1f : 0f;
      if (to == target) return;
      target = to;
      if (labelAnim != null) labelAnim.cancel();
      float from = 1f - to;
      if (!animate) { applyLabel(to); return; }
      labelAnim = ValueAnimator.ofFloat(from, to);
      labelAnim.setDuration(200);
      labelAnim.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
        @Override public void onAnimationUpdate(ValueAnimator a) { applyLabel((Float) a.getAnimatedValue()); }
      });
      labelAnim.start();
    }

    private void applyLabel(float p) {
      float s = 1f - 0.24f * p;
      label.setScaleX(s);
      label.setScaleY(s);
      label.setTranslationY(-8.4f * d * p);
    }
  }

  /** Latar: gradasi hijau gelap + equalizer yang menari dan melonjak saat mengetik */
  static class BgView extends View {
    private static final int BARS = 46;
    private final Paint bgP = new Paint(Paint.ANTI_ALIAS_FLAG), barP = new Paint(Paint.ANTI_ALIAS_FLAG), glowP = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final boolean still;
    private final long t0 = System.nanoTime();
    private float energy;
    private final float d;

    BgView(Context c, boolean still) {
      super(c);
      this.still = still;
      d = c.getResources().getDisplayMetrics().density;
    }

    void pulse(float v) { energy = Math.min(1f, energy + v); }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
      bgP.setShader(new RadialGradient(w * 0.5f, -h * 0.1f, h * 0.95f, new int[] { 0xFF0F4D2A, 0xFF082016, 0xFF050507 }, new float[] { 0f, 0.42f, 1f }, Shader.TileMode.CLAMP));
      barP.setShader(new LinearGradient(0, h, 0, h * 0.70f, 0xF222D36A, 0x1422D36A, Shader.TileMode.CLAMP));
      barP.setAlpha(70);
      glowP.setShader(new RadialGradient(w * 0.5f, h * 0.36f, w * 0.75f, 0x3322D36A, 0x0022D36A, Shader.TileMode.CLAMP));
    }

    @Override protected void onDraw(Canvas cv) {
      int w = getWidth(), h = getHeight();
      cv.drawRect(0, 0, w, h, bgP);
      cv.drawRect(0, 0, w, h, glowP);
      float t = (System.nanoTime() - t0) / 1000000f, region = h * 0.30f;
      float gap = Math.max(3 * d, w / (float) BARS * 0.28f), bw = w / (float) BARS - gap;
      energy *= 0.93f;
      for (int i = 0; i < BARS; i++) {
        float v = still ? 0.32f : 0.26f + 0.17f * (float) Math.sin(t / 900f + i * 0.45f) + 0.1f * (float) Math.sin(t / 430f + i * 0.9f);
        v += energy * (0.45f + 0.5f * (float) Math.sin(t / 85f + i * 1.7f));
        v = Math.max(0.06f, Math.min(1f, v));
        float bh = v * region * 0.92f, x = i * (bw + gap) + gap / 2f, rad = Math.min(bw / 2f, 8 * d);
        cv.drawRoundRect(x, h - bh, x + bw, h, rad, rad, barP);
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
      line.setColor(0xFF22D36A);
      fill.setStyle(Paint.Style.FILL);
      fill.setColor(0xFF22D36A);
      halo.setStyle(Paint.Style.STROKE);
      halo.setStrokeWidth(5.5f * d);
      halo.setStrokeCap(Paint.Cap.ROUND);
      halo.setColor(0xFF101A14);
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

  /** Logo: kotak hijau dengan empat batang equalizer */
  static class MarkView extends View {
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG), b = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF r = new RectF();
    private final long t0 = System.nanoTime();
    private final float d;
    private static final float[] PH = { -0.9f, -0.4f, -0.7f, -0.1f };
    private final float k;

    MarkView(Context c) { this(c, 1f); }

    MarkView(Context c, float scale) {
      super(c);
      k = scale;
      d = c.getResources().getDisplayMetrics().density;
      b.setColor(0xFF04210F);
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
      p.setShader(new LinearGradient(0, 0, w, h, 0xFF22D36A, 0xFF128A45, Shader.TileMode.CLAMP));
    }

    @Override protected void onDraw(Canvas cv) {
      int w = getWidth(), h = getHeight();
      r.set(0, 0, w, h);
      cv.drawRoundRect(r, w * 0.317f, w * 0.317f, p);
      float t = (System.nanoTime() - t0) / 1100f, bw = 6 * d * k, gap = 5 * d * k, total = 4 * bw + 3 * gap, x0 = (w - total) / 2f;
      float area = h - 30 * d * k, base = h - 15 * d * k;
      for (int i = 0; i < 4; i++) {
        float s = 0.3f + 0.7f * (0.5f + 0.5f * (float) Math.sin(2 * Math.PI * (t + PH[i])));
        float x = x0 + i * (bw + gap);
        cv.drawRoundRect(x, base - area * s, x + bw, base, 3 * d * k, 3 * d * k, b);
      }
      postInvalidateOnAnimation();
    }
  }
}

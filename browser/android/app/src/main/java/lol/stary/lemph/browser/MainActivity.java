package lol.stary.lemph.browser;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.BroadcastReceiver;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.Message;
import android.text.InputType;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.WebStorage;
import android.webkit.WebViewDatabase;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.recyclerview.widget.ItemTouchHelper;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.webkit.WebViewCompat;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Lemph Browser for Android — native WebView shell sharing the Lemph Browser UI pages. */
public class MainActivity extends Activity {
    private static final int REQ_DOWNLOAD_STORAGE = 4001;

    private BrowserState store;
    private final List<Tab> tabs = new ArrayList<>();
    private long nextTabId = 1;
    private long activeId = -1;
    private boolean drawerOpen = false;
    private boolean documentStartSupported = true;
    private int panelWidth;
    private String contentInitScript = "";
    private long extensionRevision = 0;
    private final Set<String> reservedDownloadNames = new HashSet<>();

    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private DownloadManager downloadManager;
    private DownloadReceiver downloadReceiver;
    private InputMethodManager inputMethodManager;

    private String pendingDownloadUrl;
    private String pendingDownloadUserAgent;
    private String pendingDownloadContentDisposition;
    private String pendingDownloadMimeType;

    private FrameLayout root;
    private LinearLayout mainColumn;
    private LinearLayout toolbar;
    private FrameLayout webContainer;
    private ProgressBar progressBar;
    private EditText addressInput;
    private ImageButton menuBtn, backBtn, forwardBtn, reloadBtn, bookmarkBtn, privateBtn;
    private FrameLayout drawerOverlay;
    private LinearLayout drawerPanel;
    private RecyclerView tabRecycler;
    private TabAdapter tabAdapter;
    private TextView tabCountLabel;
    private TextView drawerBrandWord, drawerBrandSub, drawerTabsLabel, drawerFootNote;
    private LinearLayout newTabButton;
    private ImageView drawerLogo;
    private View drawerDivider;
    private final List<FootItem> footItems = new ArrayList<>();

    private volatile boolean darkTheme = false;
    private boolean privateMode = false;
    private boolean restoreOverride = false;
    private int colorBg, colorChrome, colorBorder, colorText, colorText2, colorMuted;
    private int colorAccent, colorAccentSoft, colorInputBg, colorActiveBg, colorDanger;

    private class Tab {
        long id;
        String url;
        String lastFinishedUrl;
        String title;
        boolean loading;
        int blockedCount;
        Bitmap favicon;
        WebView webView;
        long webViewExtensionRevision = -1;
    }

    private static class FootItem {
        ImageView icon;
        TextView label;
    }

    private class Bridge {
        private final long tabId;

        Bridge(long tabId) {
            this.tabId = tabId;
        }

        @JavascriptInterface
        public void postMessage(String body) {
            mainHandler.post(() -> handleIpc(tabId, body));
        }

        @JavascriptInterface
        public String getTheme() {
            return darkTheme ? "dark" : "light";
        }
    }

    // ───────────────────────── Activity lifecycle ─────────────────────────

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        store = new BrowserState(this);
        contentInitScript = readAsset("ui/content_init.js");
        downloadManager = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
        inputMethodManager = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        downloadReceiver = new DownloadReceiver();
        IntentFilter downloadFilter = new IntentFilter(DownloadManager.ACTION_DOWNLOAD_COMPLETE);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(downloadReceiver, downloadFilter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            registerReceiver(downloadReceiver, downloadFilter);
        }

        buildUi();
        restoreSession();
        applyTheme();
        selectTab(activeId, false);
        handleLaunchIntent(getIntent());
        reconcileDownloads();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleLaunchIntent(intent);
    }

    @Override
    protected void onPause() {
        saveSession();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        reconcileDownloads();
    }

    @Override
    protected void onDestroy() {
        if (isFinishing()) {
            for (Tab tab : tabs) {
                if (tab.webView != null) {
                    try {
                        tab.webView.destroy();
                    } catch (Exception ignored) {
                    }
                }
            }
        }
        try {
            unregisterReceiver(downloadReceiver);
        } catch (Exception ignored) {
        }
        super.onDestroy();
    }

    @Override
    public void onConfigurationChanged(@NonNull Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        applyTheme();
    }

    @Override
    public void onBackPressed() {
        if (drawerOpen) {
            closeDrawer();
            return;
        }
        Tab active = activeTab();
        if (active != null && active.webView != null && active.webView.canGoBack()) {
            goBack();
            return;
        }
        super.onBackPressed();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_DOWNLOAD_STORAGE) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED && pendingDownloadUrl != null) {
                String url = pendingDownloadUrl;
                String ua = pendingDownloadUserAgent;
                String cd = pendingDownloadContentDisposition;
                String mime = pendingDownloadMimeType;
                pendingDownloadUrl = null;
                startDownloadNow(url, ua, cd, mime);
            } else {
                Toast.makeText(this, "Storage permission is needed to save downloads.", Toast.LENGTH_SHORT).show();
            }
        }
    }

    private void handleLaunchIntent(Intent intent) {
        if (intent == null || !Intent.ACTION_VIEW.equals(intent.getAction())) return;
        Uri data = intent.getData();
        if (data == null) return;
        String url = data.toString();
        if (BrowserState.isWebUrl(url)) {
            createTab(url, true, true);
        }
    }

    // ───────────────────────── Layout / views ─────────────────────────

    private int dp(float value) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }

    private void buildUi() {
        root = new FrameLayout(this);
        root.setFocusableInTouchMode(true);
        root.setFocusable(true);
        setContentView(root);
        root.requestFocus();

        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        Window window = getWindow();
        window.setStatusBarColor(Color.TRANSPARENT);
        window.setNavigationBarColor(Color.TRANSPARENT);
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            Insets ime = insets.getInsets(WindowInsetsCompat.Type.ime());
            v.setPadding(bars.left, bars.top, bars.right, Math.max(bars.bottom, ime.bottom));
            return insets;
        });
        ViewCompat.requestApplyInsets(root);

        mainColumn = new LinearLayout(this);
        mainColumn.setOrientation(LinearLayout.VERTICAL);
        mainColumn.setLayoutParams(new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        root.addView(mainColumn);

        toolbar = new LinearLayout(this);
        toolbar.setOrientation(LinearLayout.HORIZONTAL);
        toolbar.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.setPadding(dp(5), dp(5), dp(6), dp(5));
        LinearLayout.LayoutParams toolbarLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(54));
        mainColumn.addView(toolbar, toolbarLp);

        menuBtn = makeToolButton(R.drawable.ic_menu, "Tabs", v -> toggleDrawer());
        toolbar.addView(menuBtn, toolButtonLp());
        backBtn = makeToolButton(R.drawable.ic_back, "Back", v -> goBack());
        toolbar.addView(backBtn, toolButtonLp());
        forwardBtn = makeToolButton(R.drawable.ic_forward, "Forward", v -> goForward());
        toolbar.addView(forwardBtn, toolButtonLp());
        reloadBtn = makeToolButton(R.drawable.ic_reload, "Reload", v -> reloadOrStop());
        toolbar.addView(reloadBtn, toolButtonLp());

        addressInput = new EditText(this);
        addressInput.setSingleLine(true);
        addressInput.setImeOptions(EditorInfo.IME_ACTION_GO);
        addressInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        addressInput.setHint("Search or enter URL");
        addressInput.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        addressInput.setSelectAllOnFocus(true);
        addressInput.setPadding(dp(14), 0, dp(14), 0);
        addressInput.setBackgroundResource(R.drawable.bg_address);
        addressInput.setOnEditorActionListener((v, actionId, event) -> {
            if (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER) {
                if (event.getAction() == KeyEvent.ACTION_DOWN) navigateFromOmnibox();
                return true;
            }
            if (actionId == EditorInfo.IME_ACTION_GO || actionId == EditorInfo.IME_ACTION_DONE || actionId == EditorInfo.IME_ACTION_SEARCH) {
                navigateFromOmnibox();
                return true;
            }
            return false;
        });
        addressInput.setOnFocusChangeListener((v, hasFocus) -> {
            if (!hasFocus) updateAddressBar(true);
        });
        LinearLayout.LayoutParams addressLp = new LinearLayout.LayoutParams(0, dp(38), 1f);
        addressLp.setMargins(dp(3), 0, dp(3), 0);
        toolbar.addView(addressInput, addressLp);

        bookmarkBtn = makeToolButton(R.drawable.ic_star_outline, "Bookmark", v -> toggleBookmarkActive());
        toolbar.addView(bookmarkBtn, toolButtonLp());
        privateBtn = makeToolButton(R.drawable.ic_private, "Private browsing", v -> togglePrivateMode());
        toolbar.addView(privateBtn, toolButtonLp());

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setMax(100);
        progressBar.setVisibility(View.GONE);
        mainColumn.addView(progressBar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(2)));

        webContainer = new FrameLayout(this);
        mainColumn.addView(webContainer, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        buildDrawer();
    }

    private LinearLayout.LayoutParams toolButtonLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(34), dp(34));
        lp.setMargins(dp(2), 0, dp(2), 0);
        return lp;
    }

    private ImageButton makeToolButton(int iconRes, String description, View.OnClickListener listener) {
        ImageButton button = new ImageButton(this);
        button.setImageResource(iconRes);
        button.setContentDescription(description);
        button.setScaleType(ImageView.ScaleType.FIT_CENTER);
        button.setPadding(dp(7), dp(7), dp(7), dp(7));
        button.setBackgroundResource(android.R.drawable.list_selector_background);
        button.setLayoutParams(toolButtonLp());
        button.setOnClickListener(listener);
        return button;
    }

    private void buildDrawer() {
        drawerOverlay = new FrameLayout(this);
        drawerOverlay.setLayoutParams(new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        drawerOverlay.setVisibility(View.GONE);
        drawerOverlay.setClickable(true);
        root.addView(drawerOverlay);

        View scrim = new View(this);
        scrim.setBackgroundColor(Color.argb(140, 0, 0, 0));
        scrim.setLayoutParams(new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        scrim.setOnClickListener(v -> closeDrawer());
        drawerOverlay.addView(scrim);

        int screenWidth = getResources().getDisplayMetrics().widthPixels;
        panelWidth = Math.min(dp(312), Math.round(screenWidth * 0.84f));
        drawerPanel = new LinearLayout(this);
        drawerPanel.setOrientation(LinearLayout.VERTICAL);
        drawerPanel.setClickable(true);
        drawerPanel.setElevation(dp(12));
        FrameLayout.LayoutParams panelLp = new FrameLayout.LayoutParams(panelWidth, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.START);
        drawerOverlay.addView(drawerPanel, panelLp);

        LinearLayout brand = new LinearLayout(this);
        brand.setOrientation(LinearLayout.HORIZONTAL);
        brand.setGravity(Gravity.CENTER_VERTICAL);
        brand.setPadding(dp(14), dp(12), dp(12), dp(6));
        drawerPanel.addView(brand, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(52)));

        drawerLogo = new ImageView(this);
        drawerLogo.setImageResource(R.drawable.ic_lemph);
        brand.addView(drawerLogo, new LinearLayout.LayoutParams(dp(26), dp(26)));

        drawerBrandWord = new TextView(this);
        drawerBrandWord.setText("Lemph");
        drawerBrandWord.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        drawerBrandWord.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams brandWordLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        brandWordLp.setMargins(dp(7), 0, dp(6), 0);
        brand.addView(drawerBrandWord, brandWordLp);

        drawerBrandSub = new TextView(this);
        drawerBrandSub.setText("BROWSER");
        drawerBrandSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9);
        drawerBrandSub.setTypeface(Typeface.DEFAULT_BOLD);
        drawerBrandSub.setLetterSpacing(0.06f);
        drawerPanelBrandSub(brand);

        // New Tab button
        newTabButton = new LinearLayout(this);
        newTabButton.setOrientation(LinearLayout.HORIZONTAL);
        newTabButton.setGravity(Gravity.CENTER_VERTICAL);
        newTabButton.setPadding(dp(12), 0, dp(12), 0);
        ImageView plus = new ImageView(this);
        plus.setImageResource(R.drawable.ic_plus);
        newTabButton.addView(plus, new LinearLayout.LayoutParams(dp(16), dp(16)));
        TextView newTabLabel = new TextView(this);
        newTabLabel.setText("New Tab");
        newTabLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        newTabLabel.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams ntLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ntLp.setMargins(dp(10), 0, 0, 0);
        newTabButton.addView(newTabLabel, ntLp);
        LinearLayout.LayoutParams newTabLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(38));
        newTabLp.setMargins(dp(10), dp(3), dp(10), dp(8));
        drawerPanel.addView(newTabButton, newTabLp);
        newTabButton.setOnClickListener(v -> {
            createTab(store.settings.newTabStoredUrl(), true, true);
            closeDrawer();
        });

        LinearLayout tabsHeader = new LinearLayout(this);
        tabsHeader.setOrientation(LinearLayout.HORIZONTAL);
        tabsHeader.setGravity(Gravity.CENTER_VERTICAL);
        tabsHeader.setPadding(dp(16), dp(4), dp(14), dp(4));
        drawerTabsLabel = new TextView(this);
        drawerTabsLabel.setText("TABS");
        drawerTabsLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        drawerTabsLabel.setTypeface(Typeface.DEFAULT_BOLD);
        drawerTabsLabel.setLetterSpacing(0.07f);
        tabsHeader.addView(drawerTabsLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        tabCountLabel = new TextView(this);
        tabCountLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        tabCountLabel.setGravity(Gravity.CENTER);
        tabCountLabel.setPadding(dp(6), dp(1), dp(6), dp(1));
        tabsHeader.addView(tabCountLabel, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        drawerPanel.addView(tabsHeader, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        tabRecycler = new RecyclerView(this);
        tabRecycler.setLayoutManager(new LinearLayoutManager(this));
        tabAdapter = new TabAdapter();
        tabRecycler.setAdapter(tabAdapter);
        ItemTouchHelper touchHelper = new ItemTouchHelper(new ItemTouchHelper.SimpleCallback(ItemTouchHelper.UP | ItemTouchHelper.DOWN, 0) {
            @Override
            public boolean onMove(@NonNull RecyclerView recyclerView, @NonNull RecyclerView.ViewHolder viewHolder, @NonNull RecyclerView.ViewHolder target) {
                int from = viewHolder.getAdapterPosition();
                int to = target.getAdapterPosition();
                if (from < 0 || to < 0 || from >= tabs.size() || to >= tabs.size()) return false;
                Tab moved = tabs.remove(from);
                tabs.add(to, moved);
                tabAdapter.notifyItemMoved(from, to);
                saveSession();
                return true;
            }

            @Override
            public void onSwiped(@NonNull RecyclerView.ViewHolder viewHolder, int direction) {
            }
        });
        touchHelper.attachToRecyclerView(tabRecycler);
        LinearLayout.LayoutParams recyclerLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        recyclerLp.setMargins(dp(8), 0, dp(8), dp(6));
        drawerPanel.addView(tabRecycler, recyclerLp);

        drawerDivider = new View(this);
        drawerPanel.addView(drawerDivider, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));

        LinearLayout footer = new LinearLayout(this);
        footer.setOrientation(LinearLayout.VERTICAL);
        footer.setPadding(dp(8), dp(6), dp(8), dp(6));
        drawerPanel.addView(footer, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        addFootItem(footer, R.drawable.ic_history, "History", "history");
        addFootItem(footer, R.drawable.ic_star_outline, "Bookmarks", "bookmarks");
        addFootItem(footer, R.drawable.ic_download, "Downloads", "downloads");
        addFootItem(footer, R.drawable.ic_puzzle, "Extensions", "extensions");
        addFootItem(footer, R.drawable.ic_lock, "Passwords", "passwords");
        addFootItem(footer, R.drawable.ic_settings, "Settings", "settings");

        drawerFootNote = new TextView(this);
        drawerFootNote.setText("Built around Lemph Search");
        drawerFootNote.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        drawerFootNote.setPadding(dp(12), dp(2), dp(12), dp(8));
        footer.addView(drawerFootNote);
    }

    private void drawerPanelBrandSub(LinearLayout parent) {
        GradientDrawable pill = new GradientDrawable();
        pill.setCornerRadius(dp(999));
        pill.setStroke(dp(1), Color.parseColor("#D0D4D9"));
        pill.setColor(Color.TRANSPARENT);
        drawerBrandSub.setBackground(pill);
        drawerBrandSub.setPadding(dp(6), dp(2), dp(6), dp(2));
        parent.addView(drawerBrandSub);
    }

    private void addFootItem(LinearLayout footer, int iconRes, String label, String page) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(10), 0, dp(10), 0);
        row.setBackgroundResource(android.R.drawable.list_selector_background);
        ImageView icon = new ImageView(this);
        icon.setImageResource(iconRes);
        row.addView(icon, new LinearLayout.LayoutParams(dp(18), dp(18)));
        TextView text = new TextView(this);
        text.setText(label);
        text.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        LinearLayout.LayoutParams textLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        textLp.setMargins(dp(12), 0, 0, 0);
        row.addView(text, textLp);
        row.setOnClickListener(v -> {
            openInternalTab(page, true);
            closeDrawer();
        });
        footer.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(38)));
        FootItem item = new FootItem();
        item.icon = icon;
        item.label = text;
        footItems.add(item);
    }

    private GradientDrawable roundRect(int fillColor, float radiusPx, int strokeWidthPx, int strokeColor) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fillColor);
        drawable.setCornerRadius(radiusPx);
        if (strokeWidthPx > 0) drawable.setStroke(strokeWidthPx, strokeColor);
        return drawable;
    }

    private void toggleDrawer() {
        if (drawerOpen) closeDrawer();
        else openDrawer();
    }

    private void openDrawer() {
        refreshTabList();
        drawerOverlay.setVisibility(View.VISIBLE);
        drawerOpen = true;
        drawerPanel.setTranslationX(-panelWidth);
        drawerPanel.animate().translationX(0).setDuration(180).start();
        hideKeyboard();
    }

    private void closeDrawer() {
        if (!drawerOpen) return;
        drawerOpen = false;
        drawerPanel.animate().translationX(-panelWidth).setDuration(160).withEndAction(() -> {
            if (!drawerOpen) {
                drawerOverlay.setVisibility(View.GONE);
                if (addressInput != null && addressInput.hasFocus()) {
                    addressInput.clearFocus();
                    root.requestFocus();
                }
            }
        }).start();
    }

    private void hideKeyboard() {
        if (inputMethodManager != null) {
            try {
                inputMethodManager.hideSoftInputFromWindow(addressInput.getWindowToken(), 0);
            } catch (Exception ignored) {
            }
        }
    }

    // ───────────────────────── Theme ─────────────────────────

    private void resolveColors() {
        if (privateMode) {
            darkTheme = true;
        } else {
            String theme = store.settings.theme;
            if ("dark".equals(theme)) darkTheme = true;
            else if ("light".equals(theme)) darkTheme = false;
            else {
                int mode = getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
                darkTheme = mode == Configuration.UI_MODE_NIGHT_YES;
            }
        }
        if (darkTheme) {
            colorBg = Color.parseColor("#202124");
            colorChrome = Color.parseColor("#202124");
            colorBorder = Color.parseColor("#3c4043");
            colorText = Color.parseColor("#e8eaed");
            colorText2 = Color.parseColor("#bdc1c6");
            colorMuted = Color.parseColor("#9aa0a6");
            colorAccent = Color.parseColor("#8ab4f8");
            colorAccentSoft = Color.parseColor("#394457");
            colorInputBg = Color.parseColor("#292a2d");
            colorActiveBg = Color.parseColor("#394457");
            colorDanger = Color.parseColor("#f28b82");
        } else {
            colorBg = Color.parseColor("#ffffff");
            colorChrome = Color.parseColor("#ffffff");
            colorBorder = Color.parseColor("#dfe1e5");
            colorText = Color.parseColor("#202124");
            colorText2 = Color.parseColor("#3c4043");
            colorMuted = Color.parseColor("#5f6368");
            colorAccent = Color.parseColor("#1a73e8");
            colorAccentSoft = Color.parseColor("#e8f0fe");
            colorInputBg = Color.parseColor("#f1f3f4");
            colorActiveBg = Color.parseColor("#d2e3fc");
            colorDanger = Color.parseColor("#d93025");
        }
    }

    private void applyTheme() {
        resolveColors();
        root.setBackgroundColor(colorChrome);
        toolbar.setBackgroundColor(colorChrome);
        toolbar.setElevation(dp(2));

        Window window = getWindow();
        window.setStatusBarColor(Color.TRANSPARENT);
        if (Build.VERSION.SDK_INT >= 27) {
            window.setNavigationBarColor(Color.TRANSPARENT);
        } else {
            window.setNavigationBarColor(darkTheme ? colorChrome : Color.parseColor("#202124"));
        }
        View decor = window.getDecorView();
        int flags = decor.getSystemUiVisibility();
        if (darkTheme) {
            flags &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= 27) flags &= ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        } else {
            flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= 27) flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        }
        decor.setSystemUiVisibility(flags);

        progressBar.setProgressTintList(ColorStateList.valueOf(colorAccent));
        addressInput.setTextColor(colorText);
        addressInput.setHintTextColor(colorMuted);
        addressInput.setBackground(roundRect(colorInputBg, dp(20), 0, Color.TRANSPARENT));
        menuBtn.setColorFilter(colorText);
        backBtn.setColorFilter(colorText);
        forwardBtn.setColorFilter(colorText);
        reloadBtn.setColorFilter(colorText);
        backBtn.setAlpha(backBtn.isEnabled() ? 1f : 0.35f);
        forwardBtn.setAlpha(forwardBtn.isEnabled() ? 1f : 0.35f);

        drawerPanel.setBackgroundColor(darkTheme ? Color.parseColor("#202124") : Color.parseColor("#f5f6f7"));
        drawerBrandWord.setTextColor(colorText);
        drawerBrandSub.setTextColor(colorMuted);
        GradientDrawable pill = new GradientDrawable();
        pill.setCornerRadius(dp(999));
        pill.setStroke(dp(1), colorBorder);
        pill.setColor(Color.TRANSPARENT);
        drawerBrandSub.setBackground(pill);
        drawerTabsLabel.setTextColor(colorMuted);
        tabCountLabel.setTextColor(colorMuted);
        tabCountLabel.setBackground(roundRect(darkTheme ? Color.parseColor("#35363a") : Color.parseColor("#e8eaed"), dp(999), 0, Color.TRANSPARENT));
        newTabButton.setBackground(roundRect(colorBg, dp(8), dp(1), colorBorder));
        if (newTabButton.getChildAt(0) instanceof ImageView) ((ImageView) newTabButton.getChildAt(0)).setColorFilter(colorAccent);
        if (newTabButton.getChildAt(1) instanceof TextView) ((TextView) newTabButton.getChildAt(1)).setTextColor(colorText2);
        drawerDivider.setBackgroundColor(colorBorder);
        for (FootItem item : footItems) {
            item.icon.setColorFilter(colorMuted);
            item.label.setTextColor(colorText2);
        }
        drawerFootNote.setTextColor(colorMuted);

        updateBookmarkButton();
        if (tabAdapter != null) tabAdapter.notifyDataSetChanged();
        for (Tab tab : tabs) applyThemeToTab(tab);
        updateAddressBar(true);
    }

    private boolean isLemphSiteUrl(String url) {
        String host = BrowserState.hostOf(url);
        return "lemph.stary.lol".equals(host) || host.endsWith(".lemph.stary.lol");
    }

    private void applyThemeToTab(Tab tab) {
        if (tab == null || tab.webView == null || tab.url == null) return;
        String resolved = darkTheme ? "dark" : "light";
        if (BrowserState.internalKind(tab.url) != null) {
            evalOnTab(tab, "window.lemphSetTheme && window.lemphSetTheme(" + JSONObject.quote(resolved) + ");");
        } else if (BrowserState.isWebUrl(tab.url) && isLemphSiteUrl(tab.url)) {
            String color = darkTheme ? "#202124" : "#ffffff";
            String js = "(function(){try{localStorage.setItem('lemph-theme'," + JSONObject.quote(resolved)
                    + ");document.documentElement.dataset.theme=" + JSONObject.quote(resolved)
                    + ";var m=document.querySelector('meta[name=\"theme-color\"]');if(m)m.setAttribute('content',"
                    + JSONObject.quote(color) + ");}catch(e){}})();";
            evalOnTab(tab, js);
        }
    }

    // ───────────────────────── Private browsing ─────────────────────────

    private void clearPrivateWebData() {
        try { CookieManager.getInstance().removeAllCookies(null); } catch (Exception ignored) {}
        try { CookieManager.getInstance().flush(); } catch (Exception ignored) {}
        try { WebStorage.getInstance().deleteAllData(); } catch (Exception ignored) {}
        try {
            WebViewDatabase db = WebViewDatabase.getInstance(this);
            db.clearFormData();
            db.clearHttpAuthUsernamePassword();
        } catch (Exception ignored) {}
    }

    private void destroyAllTabsForPrivate() {
        for (Tab tab : tabs) {
            if (tab.webView != null) {
                try {
                    tab.webView.stopLoading();
                    tab.webView.clearCache(true);
                    tab.webView.clearHistory();
                    tab.webView.destroy();
                } catch (Exception ignored) {}
                tab.webView = null;
            }
        }
        tabs.clear();
        activeId = -1;
        webContainer.removeAllViews();
    }

    private void togglePrivateMode() {
        clearOmniboxFocus();
        if (!privateMode) {
            saveSession();
            privateMode = true;
            destroyAllTabsForPrivate();
            clearPrivateWebData();
            applyTheme();
            createTab(BrowserState.NEWTAB_FRIENDLY, true, true);
            Toast.makeText(this, "Private browsing on — dark mode, HTTPS-only, ad blocking", Toast.LENGTH_SHORT).show();
        } else {
            privateMode = false;
            destroyAllTabsForPrivate();
            clearPrivateWebData();
            applyTheme();
            restoreOverride = true;
            restoreSession();
            restoreOverride = false;
            if (activeId == -1 && !tabs.isEmpty()) activeId = tabs.get(0).id;
            selectTab(activeId, false);
            applyTheme();
            Toast.makeText(this, "Private browsing off", Toast.LENGTH_SHORT).show();
        }
        updateToolbarState();
        updateAddressBar(true);
        refreshTabList();
    }

    // ───────────────────────── Tab model / WebViews ─────────────────────────

    private Tab activeTab() {
        return findTab(activeId);
    }

    private Tab findTab(long id) {
        for (Tab tab : tabs) {
            if (tab.id == id) return tab;
        }
        return null;
    }

    private void restoreSession() {
        boolean restored = false;
        if (store.settings.restoreSession || restoreOverride) {
            JSONObject session = store.loadSession();
            if (session != null) {
                JSONArray savedTabs = session.optJSONArray("tabs");
                if (savedTabs != null && savedTabs.length() > 0) {
                    int activeIndex = session.optInt("active", 0);
                    long restoredActive = -1;
                    int max = Math.min(savedTabs.length(), 50);
                    for (int i = 0; i < max; i++) {
                        JSONObject saved = savedTabs.optJSONObject(i);
                        if (saved == null) continue;
                        String url = BrowserState.normalizeStoredTabUrl(saved.optString("url", ""), store.settings);
                        String title = saved.optString("title", "").trim();
                        if (title.isEmpty()) title = BrowserState.fallbackTitle(url);
                        Tab tab = new Tab();
                        tab.id = nextTabId++;
                        tab.url = url;
                        tab.title = title;
                        tabs.add(tab);
                        if (i == activeIndex) restoredActive = tab.id;
                    }
                    if (!tabs.isEmpty()) {
                        activeId = restoredActive != -1 ? restoredActive : tabs.get(0).id;
                        restored = true;
                    }
                }
            }
        }
        if (!restored || tabs.isEmpty()) {
            Tab tab = new Tab();
            tab.id = nextTabId++;
            tab.url = BrowserState.normalizeStoredTabUrl(store.settings.newTabStoredUrl(), store.settings);
            tab.title = BrowserState.fallbackTitle(tab.url);
            tabs.add(tab);
            activeId = tab.id;
        }
    }

    private Tab createTab(String storedUrl, boolean select, boolean load) {
        String url = storedUrl == null ? store.settings.newTabStoredUrl() : storedUrl;
        url = BrowserState.normalizeStoredTabUrl(url, store.settings);
        Tab tab = new Tab();
        tab.id = nextTabId++;
        tab.url = url;
        tab.title = BrowserState.fallbackTitle(url);
        tabs.add(tab);
        if (select) {
            activeId = tab.id;
            clearOmniboxFocus();
            ensureWebView(tab, load);
            attachActiveWebView();
            updateToolbarState();
            updateAddressBar(true);
            closeDrawer();
        }
        refreshTabList();
        saveSession();
        return tab;
    }

    private Tab createWindowTab() {
        Tab tab = new Tab();
        tab.id = nextTabId++;
        tab.url = "";
        tab.title = "New Tab";
        tabs.add(tab);
        activeId = tab.id;
        ensureWebView(tab, false);
        return tab;
    }

    private void selectTab(long id, boolean closeDrawer) {
        Tab target = findTab(id);
        if (target == null) return;
        boolean alreadyAttached = target.id == activeId && target.webView != null && target.webView.getParent() == webContainer;
        activeId = id;
        clearOmniboxFocus();
        if (!alreadyAttached) {
            ensureWebView(target, true);
            attachActiveWebView();
        }
        updateToolbarState();
        updateAddressBar(true);
        refreshTabList();
        saveSession();
        if (closeDrawer) closeDrawer();
    }

    private void attachActiveWebView() {
        webContainer.removeAllViews();
        Tab active = activeTab();
        if (active != null && active.webView != null) {
            if (active.webView.getParent() instanceof ViewGroup) {
                ((ViewGroup) active.webView.getParent()).removeView(active.webView);
            }
            webContainer.addView(active.webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void ensureWebView(Tab tab, boolean load) {
        if (tab.webView != null) {
            if (load && !tab.loading && tab.url != null && !tab.url.isEmpty()) {
                // already loaded previously; do not reload on tab switch
            }
            return;
        }
        WebView wv = new WebView(this);
        tab.webView = wv;
        tab.webViewExtensionRevision = extensionRevision;
        WebSettings settings = wv.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setSupportZoom(true);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setSupportMultipleWindows(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(true);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setSafeBrowsingEnabled(true);
        settings.setMixedContentMode(store.settings.httpsOnly
                ? WebSettings.MIXED_CONTENT_NEVER_ALLOW
                : WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(wv, true);
        wv.setBackgroundColor(BrowserState.internalKind(tab.url) != null ? colorBg : Color.WHITE);
        wv.setOnTouchListener((v, event) -> {
            if (event.getAction() == MotionEvent.ACTION_DOWN) clearOmniboxFocus();
            return false;
        });
        wv.addJavascriptInterface(new Bridge(tab.id), "LemphAndroid");
        String initScript = buildDocumentStartScript();
        if (documentStartSupported) {
            try {
                WebViewCompat.addDocumentStartJavaScript(wv, initScript, Collections.singleton("*"));
            } catch (Throwable ignored) {
                documentStartSupported = false;
            }
        }
        wv.setWebViewClient(new TabWebViewClient(tab));
        wv.setWebChromeClient(new TabWebChromeClient(tab));
        wv.setDownloadListener((url, userAgent, contentDisposition, mimetype, contentLength) -> {
            if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                startDownload(url, userAgent, contentDisposition, mimetype);
                tab.loading = false;
                if (tab.lastFinishedUrl != null && !tab.lastFinishedUrl.isEmpty()) {
                    tab.url = tab.lastFinishedUrl;
                }
                if (tab.id == activeId) {
                    updateToolbarState();
                    updateAddressBar(true);
                }
                refreshTabList();
                saveSession();
            } else {
                Toast.makeText(MainActivity.this, "This download type is not supported yet.", Toast.LENGTH_SHORT).show();
            }
        });
        if (load && tab.url != null && !tab.url.isEmpty()) {
            tab.loading = true;
            wv.loadUrl(BrowserState.actualAssetUrl(tab.url));
        }
    }

    private String buildDocumentStartScript() {
        StringBuilder builder = new StringBuilder();
        builder.append("(function(){try{if(/(^|\\.)lemph\\.stary\\.lol$/.test(location.hostname)){var t=(window.LemphAndroid&&window.LemphAndroid.getTheme)?window.LemphAndroid.getTheme():'';if(t==='dark'||t==='light'){localStorage.setItem('lemph-theme',t);}else{localStorage.removeItem('lemph-theme');}}}catch(e){}})();\n");
        builder.append("window.ipc = { postMessage: function (message) { try { if (window.LemphAndroid && window.LemphAndroid.postMessage) window.LemphAndroid.postMessage(String(message)); } catch (e) {} } };\n");
        try {
            JSONObject privacy = new JSONObject();
            privacy.put("adBlocking", privateMode || store.settings.adBlocking);
            privacy.put("trackerBlocking", privateMode || store.settings.trackerBlocking);
            privacy.put("httpsOnly", privateMode || store.settings.httpsOnly);
            builder.append("window.__lemphPrivacy = ").append(privacy.toString()).append(";\n");
        } catch (Exception ignored) {
            builder.append("window.__lemphPrivacy = {adBlocking:true,trackerBlocking:true,httpsOnly:true};\n");
        }
        builder.append(contentInitScript);
        for (String extScript : store.enabledExtensionScripts()) {
            builder.append("\n");
            builder.append(extScript);
        }
        return builder.toString();
    }

    private void navigateTabToStored(Tab tab, String storedUrl) {
        if (tab == null) return;
        String url = BrowserState.normalizeStoredTabUrl(storedUrl, store.settings);
        tab.url = url;
        String kind = BrowserState.internalKind(url);
        if (kind != null) {
            tab.title = BrowserState.internalTitle(kind);
            tab.favicon = null;
        } else if (tab.title == null || tab.title.trim().isEmpty()) {
            tab.title = BrowserState.fallbackTitle(url);
        }
        ensureWebView(tab, false);
        tab.loading = true;
        if (tab.webView != null) {
            tab.webView.loadUrl(BrowserState.actualAssetUrl(url));
        }
        refreshTabList();
        if (tab.id == activeId) {
            updateToolbarState();
            updateAddressBar(true);
        }
        saveSession();
    }

    private void openInternalTab(String page, boolean closeDrawer) {
        String friendly;
        switch (page) {
            case "newtab": friendly = BrowserState.NEWTAB_FRIENDLY; break;
            case "settings": friendly = BrowserState.SETTINGS_FRIENDLY; break;
            case "history": friendly = BrowserState.HISTORY_FRIENDLY; break;
            case "bookmarks": friendly = BrowserState.BOOKMARKS_FRIENDLY; break;
            case "downloads": friendly = BrowserState.DOWNLOADS_FRIENDLY; break;
            case "extensions": friendly = BrowserState.EXTENSIONS_FRIENDLY; break;
            case "passwords": friendly = BrowserState.PASSWORDS_FRIENDLY; break;
            default: return;
        }
        for (Tab tab : tabs) {
            if (friendly.equals(BrowserState.friendlyUrl(tab.url))) {
                selectTab(tab.id, closeDrawer);
                return;
            }
        }
        createTab(friendly, true, true);
        if (closeDrawer) closeDrawer();
    }

    private void closeTab(long id) {
        Tab tab = findTab(id);
        if (tab == null) return;
        int index = tabs.indexOf(tab);
        boolean wasActive = activeId == id;
        tabs.remove(tab);
        if (wasActive) activeId = -1;
        if (tab.webView != null) {
            if (tab.webView.getParent() instanceof ViewGroup) {
                ((ViewGroup) tab.webView.getParent()).removeView(tab.webView);
            }
            try {
                tab.webView.stopLoading();
                tab.webView.destroy();
            } catch (Exception ignored) {
            }
            tab.webView = null;
        }
        if (tabs.isEmpty()) {
            createTab(store.settings.newTabStoredUrl(), true, true);
            return;
        }
        if (wasActive) {
            int nextIndex = Math.min(Math.max(index, 0), tabs.size() - 1);
            activeId = tabs.get(nextIndex).id;
            Tab next = activeTab();
            ensureWebView(next, true);
            attachActiveWebView();
            updateToolbarState();
            updateAddressBar(true);
        }
        refreshTabList();
        saveSession();
    }

    private void cycleTab(int direction) {
        if (tabs.size() < 2 || activeId == -1) return;
        int index = -1;
        for (int i = 0; i < tabs.size(); i++) {
            if (tabs.get(i).id == activeId) {
                index = i;
                break;
            }
        }
        if (index < 0) return;
        int next = (index + direction + tabs.size()) % tabs.size();
        selectTab(tabs.get(next).id, false);
    }

    private void saveSession() {
        if (privateMode) return;
        try {
            JSONArray savedTabs = new JSONArray();
            int activeIndex = 0;
            for (int i = 0; i < tabs.size(); i++) {
                Tab tab = tabs.get(i);
                if (tab.id == activeId) activeIndex = i;
                JSONObject item = new JSONObject();
                item.put("url", BrowserState.friendlyUrl(tab.url));
                item.put("title", tab.title == null || tab.title.trim().isEmpty() ? BrowserState.fallbackTitle(tab.url) : tab.title);
                savedTabs.put(item);
            }
            store.saveSession(savedTabs, activeIndex);
        } catch (Exception ignored) {
        }
    }

    private void refreshTabList() {
        if (tabAdapter != null) tabAdapter.notifyDataSetChanged();
        if (tabCountLabel != null) tabCountLabel.setText(String.valueOf(tabs.size()));
    }

    // ───────────────────────── Toolbar & address bar ─────────────────────────

    private void updateToolbarState() {
        Tab active = activeTab();
        boolean canBack = active != null && active.webView != null && active.webView.canGoBack();
        boolean canForward = active != null && active.webView != null && active.webView.canGoForward();
        backBtn.setEnabled(canBack);
        forwardBtn.setEnabled(canForward);
        backBtn.setAlpha(canBack ? 1f : 0.35f);
        forwardBtn.setAlpha(canForward ? 1f : 0.35f);
        boolean loading = active != null && active.loading;
        reloadBtn.setImageResource(loading ? R.drawable.ic_stop : R.drawable.ic_reload);
        reloadBtn.setContentDescription(loading ? "Stop loading" : "Reload");
        progressBar.setVisibility(loading ? View.VISIBLE : View.GONE);
        updateBookmarkButton();
        updateAddressBar(false);
        refreshTabList();
    }

    private void updateAddressBar(boolean force) {
        if (addressInput == null) return;
        if (!force && addressInput.hasFocus()) return;
        Tab active = activeTab();
        String text = active == null ? "" : BrowserState.omniboxText(active.url);
        if (!text.equals(addressInput.getText().toString())) addressInput.setText(text);
    }

    private void clearOmniboxFocus() {
        if (addressInput != null && addressInput.hasFocus()) {
            addressInput.clearFocus();
            hideKeyboard();
        }
    }

    private void updateBookmarkButton() {
        if (bookmarkBtn == null) return;
        Tab active = activeTab();
        boolean canBookmark = active != null && BrowserState.isWebUrl(active.url);
        boolean bookmarked = canBookmark && store.isBookmarked(active.url);
        bookmarkBtn.setImageResource(bookmarked ? R.drawable.ic_star_filled : R.drawable.ic_star_outline);
        bookmarkBtn.setEnabled(canBookmark);
        bookmarkBtn.setAlpha(canBookmark ? 1f : 0.35f);
        bookmarkBtn.setColorFilter(bookmarked ? colorAccent : colorMuted);
        bookmarkBtn.setContentDescription(bookmarked ? "Remove bookmark" : "Bookmark this page");
        if (privateBtn != null) {
            privateBtn.setColorFilter(privateMode ? colorAccent : colorText);
            privateBtn.setContentDescription(privateMode ? "Private browsing is on" : "Private browsing");
            privateBtn.setAlpha(privateMode ? 1f : 0.9f);
        }
    }

    private void navigateFromOmnibox() {
        String raw = addressInput.getText().toString();
        addressInput.clearFocus();
        hideKeyboard();
        String target = privateMode
                ? BrowserState.normalizePrivateInput(raw)
                : BrowserState.normalizeStoredTabUrl(raw, store.settings);
        if (BrowserState.internalKind(target) != null) {
            openInternalTab(BrowserState.internalKind(target), true);
            return;
        }
        Tab active = activeTab();
        if (active == null) {
            createTab(target, true, true);
        } else {
            navigateTabToStored(active, target);
        }
    }

    private void focusOmnibox() {
        closeDrawer();
        addressInput.requestFocus();
        addressInput.selectAll();
        if (inputMethodManager != null) {
            mainHandler.postDelayed(() -> inputMethodManager.showSoftInput(addressInput, InputMethodManager.SHOW_IMPLICIT), 80);
        }
    }

    private void goBack() {
        clearOmniboxFocus();
        Tab active = activeTab();
        if (active != null && active.webView != null && active.webView.canGoBack()) {
            active.webView.goBack();
        }
        updateToolbarState();
    }

    private void goForward() {
        clearOmniboxFocus();
        Tab active = activeTab();
        if (active != null && active.webView != null && active.webView.canGoForward()) {
            active.webView.goForward();
        }
        updateToolbarState();
    }

    private void reloadOrStop() {
        clearOmniboxFocus();
        Tab active = activeTab();
        if (active == null || active.webView == null) return;
        if (active.loading) {
            active.webView.stopLoading();
            active.loading = false;
            updateToolbarState();
        } else if (BrowserState.isWebUrl(active.url) && active.webViewExtensionRevision != extensionRevision) {
            try {
                active.webView.stopLoading();
                active.webView.destroy();
            } catch (Exception ignored) {
            }
            active.webView = null;
            active.loading = true;
            ensureWebView(active, true);
            attachActiveWebView();
            updateToolbarState();
            saveSession();
        } else {
            active.loading = true;
            active.webView.reload();
            updateToolbarState();
        }
    }

    private void toggleBookmarkActive() {
        Tab active = activeTab();
        if (active == null || !BrowserState.isWebUrl(active.url)) return;
        boolean now = store.toggleBookmark(active.url, active.title);
        refreshInternalViews("bookmarks");
        updateBookmarkButton();
        Toast.makeText(this, now ? "Bookmark added" : "Bookmark removed", Toast.LENGTH_SHORT).show();
    }

    // ───────────────────────── Page callbacks ─────────────────────────

    private void syncTabUrlFromWebView(Tab tab, String rawUrl) {
        if (tab == null || rawUrl == null) return;
        String stored;
        if (BrowserState.internalKind(rawUrl) != null) {
            stored = BrowserState.friendlyUrl(rawUrl);
        } else if (BrowserState.isWebUrl(rawUrl)) {
            stored = rawUrl.trim();
        } else {
            return;
        }
        if (!stored.equals(tab.url)) {
            tab.url = stored;
            String kind = BrowserState.internalKind(stored);
            if (kind != null) {
                tab.title = BrowserState.internalTitle(kind);
                tab.favicon = null;
            }
        }
    }

    private class TabWebViewClient extends WebViewClient {
        private final Tab tab;

        TabWebViewClient(Tab tab) {
            this.tab = tab;
        }

        private boolean handleUrl(WebView view, String url) {
            if (url == null) return false;
            if (url.startsWith("file:///android_asset/ui/")) return false;
            if (BrowserState.internalKind(url) != null) {
                navigateTabToStored(tab, BrowserState.friendlyUrl(url));
                return true;
            }
            if ((url.startsWith("http://") || url.startsWith("https://")) && store.settings.httpsOnly) {
                String upgraded = BrowserState.upgradeToHttps(url);
                if (!upgraded.equals(url)) {
                    navigateTabToStored(tab, upgraded);
                    return true;
                }
            }
            if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("about:")) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (Exception ignored) {
            }
            return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            String url = request != null && request.getUrl() != null ? request.getUrl().toString() : "";
            if (BrowserState.shouldBlockUrl(url, store.settings)) {
                tab.blockedCount += 1;
                return new WebResourceResponse("text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
            }
            return super.shouldInterceptRequest(view, request);
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (!request.isForMainFrame()) return false;
            return handleUrl(view, request.getUrl().toString());
        }

        @SuppressWarnings("deprecation")
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            return handleUrl(view, url);
        }

        @Override
        public void onPageStarted(WebView view, String url, Bitmap favicon) {
            if (findTab(tab.id) == null) return;
            tab.loading = true;
            tab.blockedCount = 0;
            syncTabUrlFromWebView(tab, url);
            boolean internalPage = BrowserState.internalKind(tab.url) != null;
            view.setBackgroundColor(internalPage ? colorBg : Color.WHITE);
            if (!documentStartSupported) {
                view.evaluateJavascript(buildDocumentStartScript(), null);
            }
            if (tab.id == activeId) {
                progressBar.setVisibility(View.VISIBLE);
                updateToolbarState();
                updateAddressBar(false);
            }
            refreshTabList();
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (findTab(tab.id) == null) return;
            tab.loading = false;
            syncTabUrlFromWebView(tab, url);
            tab.lastFinishedUrl = tab.url;
            String kind = BrowserState.internalKind(tab.url);
            if (kind != null) {
                tab.title = BrowserState.internalTitle(kind);
            } else if (BrowserState.isWebUrl(tab.url) && !privateMode) {
                store.addVisit(tab.url, tab.title);
                refreshInternalViews("history");
                refreshInternalViews("start");
            }
            if (tab.id == activeId) {
                progressBar.setVisibility(View.GONE);
                updateToolbarState();
                updateAddressBar(false);
            }
            refreshTabList();
            saveSession();
        }

        @Override
        public void doUpdateVisitedHistory(WebView view, String url, boolean isReload) {
            if (findTab(tab.id) == null) return;
            syncTabUrlFromWebView(tab, url);
            if (tab.id == activeId) {
                updateToolbarState();
                updateAddressBar(false);
            }
            refreshTabList();
            saveSession();
        }

    }

    private class TabWebChromeClient extends WebChromeClient {
        private final Tab tab;

        TabWebChromeClient(Tab tab) {
            this.tab = tab;
        }

        @Override
        public void onProgressChanged(WebView view, int newProgress) {
            if (tab.id == activeId) {
                progressBar.setProgress(newProgress);
                progressBar.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
            }
        }

        @Override
        public void onReceivedTitle(WebView view, String title) {
            if (findTab(tab.id) == null) return;
            String kind = BrowserState.internalKind(tab.url);
            if (kind != null) {
                tab.title = BrowserState.internalTitle(kind);
            } else if (title != null && !title.trim().isEmpty()) {
                tab.title = title.trim();
                if (BrowserState.isWebUrl(tab.url) && !privateMode) {
                    store.addVisit(tab.url, tab.title);
                    refreshInternalViews("history");
                    refreshInternalViews("start");
                }
            }
            refreshTabList();
            saveSession();
        }

        @Override
        public void onReceivedIcon(WebView view, Bitmap icon) {
            if (findTab(tab.id) == null) return;
            tab.favicon = icon;
            refreshTabList();
        }

        @Override
        public boolean onCreateWindow(WebView view, boolean isDialog, boolean isUserGesture, Message resultMsg) {
            Tab newTab = createWindowTab();
            if (newTab.webView == null) return false;
            WebView.WebViewTransport transport = (WebView.WebViewTransport) resultMsg.obj;
            transport.setWebView(newTab.webView);
            resultMsg.sendToTarget();
            attachActiveWebView();
            updateToolbarState();
            updateAddressBar(true);
            refreshTabList();
            saveSession();
            closeDrawer();
            return true;
        }
    }

    // ───────────────────────── IPC bridge ─────────────────────────

    private void evalOnTab(Tab tab, String script) {
        if (tab != null && tab.webView != null) {
            tab.webView.evaluateJavascript(script, null);
        }
    }

    private void sendTheme(Tab tab) {
        evalOnTab(tab, "window.lemphSetTheme && window.lemphSetTheme(" + JSONObject.quote(darkTheme ? "dark" : "light") + ");");
    }

    private void sendHistoryToTab(Tab tab) {
        sendTheme(tab);
        evalOnTab(tab, "window.lemphSetPrivate && window.lemphSetPrivate(" + (privateMode ? "true" : "false") + ");");
        String historyJson = privateMode ? "[]" : store.history.toString();
        evalOnTab(tab, "window.lemphSetHistory && window.lemphSetHistory(" + historyJson + ");");
    }

    private void sendBookmarksToTab(Tab tab) {
        sendTheme(tab);
        evalOnTab(tab, "window.lemphSetBookmarks && window.lemphSetBookmarks(" + store.bookmarks.toString() + ");");
    }

    private void sendDownloadsToTab(Tab tab) {
        sendTheme(tab);
        evalOnTab(tab, "window.lemphSetDownloads && window.lemphSetDownloads(" + store.downloads.toString() + ");");
    }

    private void sendSettingsToTab(Tab tab) {
        sendTheme(tab);
        try {
            evalOnTab(tab, "window.lemphApplySettings && window.lemphApplySettings(" + store.settings.toJson().toString() + ", " + store.history.length() + ");");
        } catch (Exception ignored) {
        }
    }

    private void sendExtensionsToTab(Tab tab, String notice) {
        sendTheme(tab);
        try {
            JSONArray list = new JSONArray();
            for (BrowserState.Extension ext : store.extensions) list.put(ext.toJson());
            String folder = store.extensionsDir().getAbsolutePath();
            evalOnTab(tab, "window.lemphSetExtensions && window.lemphSetExtensions(" + list.toString() + ", "
                    + JSONObject.quote(folder) + ", " + JSONObject.quote(notice == null ? "" : notice) + ");");
        } catch (Exception ignored) {
        }
    }

    private void sendPasswordsToTab(Tab tab, String notice) {
        sendTheme(tab);
        evalOnTab(tab, "window.lemphSetPasswords && window.lemphSetPasswords(" + store.passwords.toString() + ", "
                + JSONObject.quote(notice == null ? "" : notice) + ");");
    }

    private void sendSettingsResult(Tab tab, boolean ok, String message, BrowserState.Settings settings) {
        try {
            String settingsJson = ok && settings != null ? settings.toJson().toString() : "null";
            evalOnTab(tab, "window.lemphSettingsResult && window.lemphSettingsResult(" + (ok ? "true" : "false") + ", "
                    + JSONObject.quote(message == null ? "" : message) + ", " + settingsJson + ", " + store.history.length() + ");");
        } catch (Exception ignored) {
        }
    }

    private void refreshInternalViews(String kind) {
        for (Tab tab : tabs) {
            if (!kind.equals(BrowserState.internalKind(tab.url)) || tab.webView == null) continue;
            if ("start".equals(kind) || "history".equals(kind)) sendHistoryToTab(tab);
            else if ("bookmarks".equals(kind)) sendBookmarksToTab(tab);
            else if ("downloads".equals(kind)) sendDownloadsToTab(tab);
            else if ("settings".equals(kind)) sendSettingsToTab(tab);
            else if ("extensions".equals(kind)) sendExtensionsToTab(tab, "");
            else if ("passwords".equals(kind)) sendPasswordsToTab(tab, "");
        }
    }

    private void refreshSettingsHistoryCounts() {
        for (Tab tab : tabs) {
            if ("settings".equals(BrowserState.internalKind(tab.url)) && tab.webView != null) {
                sendTheme(tab);
                evalOnTab(tab, "window.lemphSetHistory && window.lemphSetHistory(" + store.history.toString() + ");");
            }
        }
    }

    private void refreshExtensionsViews(Tab sender, String notice) {
        for (Tab tab : tabs) {
            if (!"extensions".equals(BrowserState.internalKind(tab.url)) || tab.webView == null) continue;
            sendExtensionsToTab(tab, tab == sender ? notice : "");
        }
    }

    private void handleIpc(long tabId, String body) {
        Tab tab = findTab(tabId);
        if (tab == null) return;
        JSONObject value;
        try {
            value = new JSONObject(body);
        } catch (Exception e) {
            return;
        }
        String cmd = value.optString("cmd", "");
        // External pages may only report URL/favicon updates or keyboard shortcuts.
        boolean internalPage = BrowserState.internalKind(tab.url) != null;
        if (!internalPage && !"content_url".equals(cmd) && !"favicon".equals(cmd) && !"shortcut".equals(cmd)
                && !"privacy_blocked".equals(cmd) && !"password_autofill_request".equals(cmd)) {
            return;
        }
        switch (cmd) {
            case "content_url": {
                String raw = value.optString("url", "");
                String stored;
                if (BrowserState.internalKind(raw) != null) stored = BrowserState.friendlyUrl(raw);
                else if (BrowserState.isWebUrl(raw)) stored = raw.trim();
                else return;
                if (!stored.equals(tab.url)) {
                    tab.url = stored;
                    String kind = BrowserState.internalKind(stored);
                    if (kind != null) tab.title = BrowserState.internalTitle(kind);
                    saveSession();
                    refreshTabList();
                    if (tab.id == activeId) {
                        updateToolbarState();
                        updateAddressBar(false);
                    }
                }
                break;
            }
            case "favicon":
                break;
            case "privacy_blocked": {
                tab.blockedCount = Math.max(0, value.optInt("count", tab.blockedCount));
                break;
            }
            case "password_autofill_request": {
                if (internalPage) break;
                JSONObject saved = store.findPasswordForUrl(tab.url);
                if (saved != null) {
                    String user = saved.optString("username", "");
                    String pass = saved.optString("password", "");
                    String host = BrowserState.hostOf(tab.url);
                    String label = user.trim().isEmpty() ? "(no username)" : user;
                    runOnUiThread(() -> new AlertDialog.Builder(this)
                            .setTitle("Autofill saved password?")
                            .setMessage("Fill the saved login for " + host + "?\nUsername: " + label)
                            .setPositiveButton("Fill", (dialog, which) -> evalOnTab(tab,
                                    "window.lemphFillPassword && window.lemphFillPassword("
                                            + JSONObject.quote(user) + ", " + JSONObject.quote(pass) + ");"))
                            .setNegativeButton("Cancel", (dialog, which) -> evalOnTab(tab,
                                    "window.lemphAutofillStatus && window.lemphAutofillStatus(null);"))
                            .setOnCancelListener(dialog -> evalOnTab(tab,
                                    "window.lemphAutofillStatus && window.lemphAutofillStatus(null);"))
                            .show());
                } else {
                    evalOnTab(tab, "window.lemphAutofillStatus && window.lemphAutofillStatus(false);");
                }
                break;
            }
            case "get_passwords": {
                if ("passwords".equals(BrowserState.internalKind(tab.url))) sendPasswordsToTab(tab, "");
                break;
            }
            case "save_password": {
                if (!"passwords".equals(BrowserState.internalKind(tab.url))) break;
                JSONObject entry = value.optJSONObject("entry");
                String notice;
                try {
                    if (entry == null) throw new IllegalArgumentException("Username and password are required.");
                    notice = store.savePasswordEntry(entry);
                } catch (IllegalArgumentException e) {
                    notice = e.getMessage();
                } catch (Exception e) {
                    notice = "Could not save password vault.";
                }
                sendPasswordsToTab(tab, notice);
                break;
            }
            case "delete_password": {
                if (!"passwords".equals(BrowserState.internalKind(tab.url))) break;
                String notice;
                try {
                    store.deletePasswordEntry(value.optString("id", ""));
                    notice = "Password deleted.";
                } catch (Exception e) {
                    notice = "Could not update password vault.";
                }
                sendPasswordsToTab(tab, notice);
                break;
            }
            case "shortcut": {
                String name = value.optString("name", "");
                if ("new_tab".equals(name)) createTab(store.settings.newTabStoredUrl(), true, true);
                else if ("close_tab".equals(name)) closeTab(tabId);
                else if ("focus_omnibox".equals(name)) focusOmnibox();
                else if ("reload".equals(name)) reloadOrStop();
                else if ("back".equals(name)) goBack();
                else if ("forward".equals(name)) goForward();
                else if ("next_tab".equals(name)) cycleTab(1);
                else if ("prev_tab".equals(name)) cycleTab(-1);
                break;
            }
            case "get_start_data":
            case "get_history":
                sendHistoryToTab(tab);
                break;
            case "get_settings":
                sendSettingsToTab(tab);
                break;
            case "get_bookmarks":
                sendBookmarksToTab(tab);
                break;
            case "get_downloads":
                sendDownloadsToTab(tab);
                break;
            case "get_extensions":
                sendExtensionsToTab(tab, "");
                break;
            case "search": {
                String q = value.optString("q", "");
                String target;
                if (q.trim().isEmpty()) {
                    target = privateMode ? "https://lemph.stary.lol/#private=1" : BrowserState.LEMPH_HOME_URL;
                } else {
                    target = privateMode ? BrowserState.privateSearchUrl(q) : BrowserState.normalizeStoredTabUrl(q, store.settings);
                }
                navigateTabToStored(tab, target);
                break;
            }
            case "open_url": {
                String raw = value.optString("url", "");
                if (BrowserState.internalKind(raw) != null) {
                    openInternalTab(BrowserState.internalKind(raw), true);
                } else if (BrowserState.isWebUrl(raw)) {
                    String target = raw;
                    if (privateMode) {
                        String privateTarget = BrowserState.privateSearchFromUrl(raw);
                        if (privateTarget != null) target = privateTarget;
                    }
                    navigateTabToStored(tab, target);
                } else if (!raw.trim().isEmpty()) {
                    navigateTabToStored(tab, privateMode ? BrowserState.normalizePrivateInput(raw) : BrowserState.normalizeStoredTabUrl(raw, store.settings));
                }
                break;
            }
            case "open_internal":
                openInternalTab(value.optString("page", ""), true);
                break;
            case "new_tab":
                createTab(store.settings.newTabStoredUrl(), true, true);
                break;
            case "toggle_bookmark":
                toggleBookmarkActive();
                break;
            case "remove_bookmark": {
                if (store.removeBookmark(value.optString("url", ""))) {
                    refreshInternalViews("bookmarks");
                    updateBookmarkButton();
                }
                break;
            }
            case "save_settings": {
                JSONObject rawSettings = value.optJSONObject("settings");
                if (rawSettings == null) {
                    sendSettingsResult(tab, false, "Invalid settings.", null);
                    break;
                }
                try {
                    String theme = rawSettings.optString("theme", "system").trim().toLowerCase();
                    if (!theme.equals("system") && !theme.equals("light") && !theme.equals("dark")) {
                        throw new IllegalArgumentException("Theme must be system, light, or dark.");
                    }
                    String searchUrl = BrowserState.validateSearchUrl(rawSettings.optString("searchUrl", BrowserState.DEFAULT_SEARCH_URL));
                    String newTabUrl = BrowserState.validateNewTabUrl(rawSettings.optString("newTabUrl", ""));
                    if (BrowserState.NEWTAB_FRIENDLY.equals(newTabUrl)) newTabUrl = "";
                    BrowserState.Settings next = new BrowserState.Settings();
                    next.theme = theme;
                    next.searchUrl = searchUrl;
                    next.newTabUrl = newTabUrl;
                    next.showSidebar = rawSettings.optBoolean("showSidebar", true);
                    next.restoreSession = rawSettings.optBoolean("restoreSession", true);
                    next.adBlocking = rawSettings.optBoolean("adBlocking", true);
                    next.trackerBlocking = rawSettings.optBoolean("trackerBlocking", true);
                    next.httpsOnly = rawSettings.optBoolean("httpsOnly", true);
                    boolean securityChanged = next.adBlocking != store.settings.adBlocking
                            || next.trackerBlocking != store.settings.trackerBlocking
                            || next.httpsOnly != store.settings.httpsOnly;
                    store.settings = next.sanitized();
                    store.saveSettings();
                    applyTheme();
                    sendSettingsResult(tab, true, "Settings saved.", store.settings);
                    for (Tab other : tabs) {
                        if (other != tab && "settings".equals(BrowserState.internalKind(other.url)) && other.webView != null) {
                            sendSettingsToTab(other);
                        }
                    }
                    if (securityChanged) reloadOpenWebTabs();
                } catch (IllegalArgumentException e) {
                    sendSettingsResult(tab, false, e.getMessage(), null);
                }
                break;
            }
            case "clear_history":
                store.history = new JSONArray();
                store.saveHistory();
                refreshInternalViews("history");
                refreshInternalViews("start");
                refreshSettingsHistoryCounts();
                break;
            case "remove_history": {
                String url = value.optString("url", "");
                boolean hasTime = value.has("visitedAt") && !value.isNull("visitedAt");
                long visitedAt = value.optLong("visitedAt", -1);
                JSONArray next = new JSONArray();
                for (int i = 0; i < store.history.length(); i++) {
                    JSONObject entry = store.history.optJSONObject(i);
                    if (entry == null) continue;
                    boolean match = url.equals(entry.optString("url")) && (!hasTime || entry.optLong("visitedAt", -2) == visitedAt);
                    if (!match) next.put(entry);
                }
                store.history = next;
                store.saveHistory();
                refreshInternalViews("history");
                refreshInternalViews("start");
                refreshSettingsHistoryCounts();
                break;
            }
            case "remove_download": {
                int id = value.optInt("id", -1);
                if (id >= 0 && store.removeDownload(id)) refreshInternalViews("downloads");
                break;
            }
            case "clear_downloads":
                store.clearDownloads();
                refreshInternalViews("downloads");
                break;
            case "open_download": {
                JSONObject item = store.findDownload(value.optInt("id", -1));
                if (item != null) openDownload(item);
                break;
            }
            case "open_downloads_folder": {
                try {
                    startActivity(new Intent(DownloadManager.ACTION_VIEW_DOWNLOADS));
                } catch (ActivityNotFoundException e) {
                    Toast.makeText(this, "No downloads app available.", Toast.LENGTH_SHORT).show();
                }
                break;
            }
            case "toggle_extension": {
                String id = value.optString("id", "");
                boolean enabled = value.optBoolean("enabled", true);
                for (BrowserState.Extension ext : store.extensions) {
                    if (ext.id.equals(id)) {
                        ext.enabled = enabled;
                        break;
                    }
                }
                store.saveExtensionStates();
                extensionRevision++;
                refreshExtensionsViews(tab, "Extension updated. Reload open pages to apply.");
                break;
            }
            case "reload_extensions":
                store.reloadExtensions();
                extensionRevision++;
                refreshExtensionsViews(tab, "Extensions reloaded from folder.");
                break;
            case "install_store_extension": {
                String notice;
                Object bundle = value.opt("bundle");
                String rawBundle = bundle instanceof JSONObject ? bundle.toString() : value.optString("bundle", "");
                try {
                    String name = store.installStoreExtension(rawBundle);
                    store.reloadExtensions();
                    extensionRevision++;
                    notice = "Installed " + name + " from the store. Reload open pages to see it.";
                } catch (IllegalArgumentException e) {
                    notice = "Could not install extension: " + e.getMessage();
                } catch (Exception e) {
                    notice = "Could not install extension.";
                }
                refreshExtensionsViews(tab, notice);
                break;
            }
            case "install_example_extension": {
                String notice;
                try {
                    store.installExampleExtension();
                    store.reloadExtensions();
                    extensionRevision++;
                    notice = "Example extension installed. Reload open pages to see it.";
                } catch (IOException e) {
                    notice = "Could not install the example extension.";
                }
                refreshExtensionsViews(tab, notice);
                break;
            }
            case "open_extensions_folder": {
                String path = store.extensionsDir().getAbsolutePath();
                try {
                    ClipboardManager clipboard = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                    clipboard.setPrimaryClip(ClipData.newPlainText("Extensions folder", path));
                    Toast.makeText(this, "Extensions folder path copied: " + path, Toast.LENGTH_LONG).show();
                } catch (Exception e) {
                    Toast.makeText(this, "Extensions folder: " + path, Toast.LENGTH_LONG).show();
                }
                break;
            }
            case "reload_pages":
                reloadOpenWebTabs();
                break;
            default:
                break;
        }
    }

    private void reloadOpenWebTabs() {
        List<Tab> webTabs = new ArrayList<>();
        for (Tab tab : tabs) {
            if (BrowserState.isWebUrl(tab.url)) webTabs.add(tab);
        }
        for (Tab tab : webTabs) {
            tab.loading = true;
            if (tab.webView != null) {
                if (tab.webView.getParent() instanceof ViewGroup) {
                    ((ViewGroup) tab.webView.getParent()).removeView(tab.webView);
                }
                try {
                    tab.webView.stopLoading();
                    tab.webView.destroy();
                } catch (Exception ignored) {
                }
                tab.webView = null;
            }
            if (tab.id == activeId) {
                ensureWebView(tab, true);
                attachActiveWebView();
            }
        }
        refreshTabList();
        updateToolbarState();
        updateAddressBar(false);
        saveSession();
    }

    // ───────────────────────── Downloads ─────────────────────────

    private void startDownload(String url, String userAgent, String contentDisposition, String mimeType) {
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            pendingDownloadUrl = url;
            pendingDownloadUserAgent = userAgent;
            pendingDownloadContentDisposition = contentDisposition;
            pendingDownloadMimeType = mimeType;
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_DOWNLOAD_STORAGE);
            return;
        }
        startDownloadNow(url, userAgent, contentDisposition, mimeType);
    }

    private String uniqueDownloadNameReserved(File dir, String suggested) {
        String filename = BrowserState.sanitizeFilename(suggested);
        int dot = filename.lastIndexOf('.');
        String stem = dot > 0 ? filename.substring(0, dot) : filename;
        String ext = dot > 0 ? filename.substring(dot) : "";
        String candidate = filename;
        int counter = 1;
        while (new File(dir, candidate).exists() || reservedDownloadNames.contains(candidate)) {
            candidate = stem + " (" + counter + ")" + ext;
            counter++;
        }
        reservedDownloadNames.add(candidate);
        return candidate;
    }

    private void startDownloadNow(String url, String userAgent, String contentDisposition, String mimeType) {
        String reservedName = null;
        try {
            File dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
            if (!dir.exists()) dir.mkdirs();
            String guess = URLUtil.guessFileName(url, contentDisposition, mimeType);
            String filename = uniqueDownloadNameReserved(dir, guess);
            reservedName = filename;
            DownloadManager.Request request = new DownloadManager.Request(Uri.parse(url));
            if (mimeType != null && !mimeType.isEmpty()) request.setMimeType(mimeType);
            if (userAgent != null && !userAgent.isEmpty()) request.addRequestHeader("User-Agent", userAgent);
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null && !cookie.isEmpty()) request.addRequestHeader("Cookie", cookie);
            request.setTitle(filename);
            request.setDescription("Lemph Browser download");
            request.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            request.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, filename);
            request.setAllowedOverMetered(true);
            request.setAllowedOverRoaming(true);
            long downloadId = downloadManager.enqueue(request);
            String path = new File(dir, filename).getAbsolutePath();
            if (!privateMode) {
                store.addDownload(url, filename, path, downloadId);
                refreshInternalViews("downloads");
            }
            Toast.makeText(this, "Downloading " + filename, Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            if (reservedName != null) reservedDownloadNames.remove(reservedName);
            Toast.makeText(this, "Could not start download.", Toast.LENGTH_SHORT).show();
        }
    }

    private class DownloadReceiver extends BroadcastReceiver {
        @Override
        public void onReceive(Context context, Intent intent) {
            long id = intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1);
            if (id != -1) mainHandler.post(() -> reconcileDownload(id));
        }
    }

    private void reconcileDownloads() {
        for (int i = 0; i < store.downloads.length(); i++) {
            JSONObject item = store.downloads.optJSONObject(i);
            if (item == null || !"in_progress".equals(item.optString("state"))) continue;
            long dmId = item.optLong("downloadId", -1);
            if (dmId > 0) reconcileDownload(dmId);
        }
    }

    private void reconcileDownload(long downloadId) {
        JSONObject existing = store.findDownloadByDownloadId(downloadId);
        if (existing == null || "done".equals(existing.optString("state"))) return;
        String reservedName = existing.optString("filename", "");
        DownloadManager.Query query = new DownloadManager.Query().setFilterById(downloadId);
        Cursor cursor = null;
        try {
            cursor = downloadManager.query(query);
            if (cursor != null && cursor.moveToFirst()) {
                int status = cursor.getInt(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
                if (status == DownloadManager.STATUS_SUCCESSFUL) {
                    long size = cursor.getLong(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES));
                    if (size < 0) size = cursor.getLong(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR));
                    store.finishDownload(downloadId, true, size, null);
                    if (!reservedName.isEmpty()) reservedDownloadNames.remove(reservedName);
                    refreshInternalViews("downloads");
                } else if (status == DownloadManager.STATUS_FAILED) {
                    store.finishDownload(downloadId, false, -1, null);
                    if (!reservedName.isEmpty()) reservedDownloadNames.remove(reservedName);
                    refreshInternalViews("downloads");
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (cursor != null) cursor.close();
        }
    }

    private void openDownload(JSONObject item) {
        if (!"done".equals(item.optString("state"))) return;
        long downloadId = item.optLong("downloadId", -1);
        try {
            if (downloadId > 0) {
                Uri uri = downloadManager.getUriForDownloadedFile(downloadId);
                if (uri != null) {
                    String mime = downloadManager.getMimeTypeForDownloadedFile(downloadId);
                    Intent intent = new Intent(Intent.ACTION_VIEW);
                    intent.setDataAndType(uri, mime != null && !mime.isEmpty() ? mime : "*/*");
                    intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(intent);
                    return;
                }
            }
            Toast.makeText(this, "The downloaded file is no longer available.", Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            Toast.makeText(this, "No app can open this file.", Toast.LENGTH_SHORT).show();
        }
    }

    // ───────────────────────── RecyclerView adapter ─────────────────────────

    private class TabAdapter extends RecyclerView.Adapter<TabAdapter.Holder> {
        class Holder extends RecyclerView.ViewHolder {
            LinearLayout row;
            ImageView icon;
            TextView title;
            ImageButton close;

            Holder(LinearLayout row) {
                super(row);
                this.row = row;
                this.icon = (ImageView) row.getChildAt(0);
                this.title = (TextView) row.getChildAt(1);
                this.close = (ImageButton) row.getChildAt(2);
            }
        }

        @Override
        public Holder onCreateViewHolder(ViewGroup parent, int viewType) {
            LinearLayout row = new LinearLayout(MainActivity.this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(dp(10), 0, dp(6), 0);
            RecyclerView.LayoutParams lp = new RecyclerView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(42));
            lp.setMargins(0, dp(2), 0, dp(2));
            row.setLayoutParams(lp);

            ImageView icon = new ImageView(MainActivity.this);
            row.addView(icon, new LinearLayout.LayoutParams(dp(17), dp(17)));

            TextView title = new TextView(MainActivity.this);
            title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            title.setSingleLine(true);
            title.setEllipsize(TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams titleLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            titleLp.setMargins(dp(10), 0, dp(8), 0);
            row.addView(title, titleLp);

            ImageButton close = new ImageButton(MainActivity.this);
            close.setImageResource(R.drawable.ic_close);
            close.setBackgroundResource(android.R.drawable.list_selector_background);
            close.setScaleType(ImageView.ScaleType.FIT_CENTER);
            close.setPadding(dp(8), dp(8), dp(8), dp(8));
            row.addView(close, new LinearLayout.LayoutParams(dp(30), dp(30)));

            return new Holder(row);
        }

        @Override
        public void onBindViewHolder(Holder holder, int position) {
            Tab tab = tabs.get(position);
            boolean active = tab.id == activeId;
            holder.row.setBackground(roundRect(active ? colorActiveBg : Color.TRANSPARENT, dp(8), 0, Color.TRANSPARENT));
            if (tab.favicon != null) {
                holder.icon.setImageBitmap(tab.favicon);
                holder.icon.clearColorFilter();
            } else {
                String kind = BrowserState.internalKind(tab.url);
                if ("settings".equals(kind)) {
                    holder.icon.setImageResource(R.drawable.ic_settings);
                    holder.icon.setColorFilter(colorMuted);
                } else if ("history".equals(kind)) {
                    holder.icon.setImageResource(R.drawable.ic_history);
                    holder.icon.setColorFilter(colorMuted);
                } else if ("bookmarks".equals(kind)) {
                    holder.icon.setImageResource(R.drawable.ic_star_outline);
                    holder.icon.setColorFilter(colorMuted);
                } else if ("downloads".equals(kind)) {
                    holder.icon.setImageResource(R.drawable.ic_download);
                    holder.icon.setColorFilter(colorMuted);
                } else if ("extensions".equals(kind)) {
                    holder.icon.setImageResource(R.drawable.ic_puzzle);
                    holder.icon.setColorFilter(colorMuted);
                } else if ("newtab".equals(kind) || "lemph.stary.lol".equals(BrowserState.hostOf(tab.url))) {
                    holder.icon.setImageResource(R.drawable.ic_lemph);
                    holder.icon.clearColorFilter();
                } else {
                    holder.icon.setImageResource(R.drawable.ic_globe);
                    holder.icon.setColorFilter(colorMuted);
                }
            }
            String title = tab.title == null || tab.title.trim().isEmpty() ? BrowserState.fallbackTitle(tab.url) : tab.title;
            holder.title.setText(title);
            holder.title.setTextColor(active ? colorText : colorText2);
            holder.title.setTypeface(active ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
            holder.close.setColorFilter(colorMuted);
            holder.row.setOnClickListener(v -> selectTab(tab.id, true));
            holder.close.setOnClickListener(v -> closeTab(tab.id));
        }

        @Override
        public int getItemCount() {
            return tabs.size();
        }
    }

    // ───────────────────────── Assets ─────────────────────────

    private String readAsset(String path) {
        try (InputStream input = getAssets().open(path)) {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[16 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            return output.toString("UTF-8");
        } catch (IOException e) {
            return "";
        }
    }
}

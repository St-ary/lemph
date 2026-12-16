package lol.stary.lemph.browser;

import android.content.Context;
import android.net.Uri;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.MalformedURLException;
import java.net.URL;
import java.net.URLEncoder;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Persistent state, settings, history, bookmarks, downloads, extensions and URL helpers. */
public class BrowserState {
    public static final String DEFAULT_SEARCH_URL = "https://lemph.stary.lol/search?q={query}";
    public static final String LEMPH_HOME_URL = "https://lemph.stary.lol/";
    public static final String NEWTAB_FRIENDLY = "lemph://newtab";
    public static final String SETTINGS_FRIENDLY = "lemph://settings";
    public static final String HISTORY_FRIENDLY = "lemph://history";
    public static final String BOOKMARKS_FRIENDLY = "lemph://bookmarks";
    public static final String DOWNLOADS_FRIENDLY = "lemph://downloads";
    public static final String EXTENSIONS_FRIENDLY = "lemph://extensions";
    public static final String PASSWORDS_FRIENDLY = "lemph://passwords";
    public static final String ASSET_BASE = "file:///android_asset/ui/";
    public static final int MAX_HISTORY = 300;
    public static final int MAX_BOOKMARKS = 200;
    public static final int MAX_DOWNLOADS = 100;
    private static final long MAX_EXTENSION_FILE_BYTES = 512 * 1024;
    private static final int MAX_EXTENSION_TOTAL_BYTES = 1024 * 1024;

    public static class Settings {
        public String theme = "system";
        public String searchUrl = DEFAULT_SEARCH_URL;
        public String newTabUrl = "";
        public boolean showSidebar = true;
        public boolean restoreSession = true;
        public boolean adBlocking = true;
        public boolean trackerBlocking = true;
        public boolean httpsOnly = true;

        public JSONObject toJson() throws JSONException {
            JSONObject o = new JSONObject();
            o.put("theme", theme);
            o.put("searchUrl", searchUrl);
            o.put("newTabUrl", newTabUrl);
            o.put("showSidebar", showSidebar);
            o.put("restoreSession", restoreSession);
            o.put("adBlocking", adBlocking);
            o.put("trackerBlocking", trackerBlocking);
            o.put("httpsOnly", httpsOnly);
            return o;
        }

        public String newTabStoredUrl() {
            return newTabUrl == null || newTabUrl.trim().isEmpty() ? NEWTAB_FRIENDLY : newTabUrl.trim();
        }

        public Settings sanitized() {
            if (!theme.equals("system") && !theme.equals("light") && !theme.equals("dark")) {
                theme = "system";
            }
            try {
                searchUrl = validateSearchUrl(searchUrl);
            } catch (IllegalArgumentException e) {
                searchUrl = DEFAULT_SEARCH_URL;
            }
            try {
                newTabUrl = validateNewTabUrl(newTabUrl);
            } catch (IllegalArgumentException e) {
                newTabUrl = "";
            }
            if (NEWTAB_FRIENDLY.equals(newTabUrl)) newTabUrl = "";
            return this;
        }
    }

    public static class Extension {
        public String id;
        public String name;
        public String version;
        public String description;
        public List<String> matches = new ArrayList<>();
        public boolean enabled = true;
        public String runAt = "document_end";
        public String folder = "";
        public List<String> jsFiles = new ArrayList<>();
        public List<String> cssFiles = new ArrayList<>();
        public String initScript = "";

        public JSONObject toJson() throws JSONException {
            JSONObject o = new JSONObject();
            o.put("id", id);
            o.put("name", name);
            o.put("version", version);
            o.put("description", description);
            o.put("matches", new JSONArray(matches));
            o.put("enabled", enabled);
            o.put("runAt", runAt);
            o.put("jsFiles", new JSONArray(jsFiles));
            o.put("cssFiles", new JSONArray(cssFiles));
            o.put("folder", folder);
            return o;
        }
    }

    private final Context context;
    public Settings settings = new Settings();
    public JSONArray history = new JSONArray();
    public JSONArray bookmarks = new JSONArray();
    public JSONArray downloads = new JSONArray();
    public List<Extension> extensions = new ArrayList<>();
    public JSONArray passwords = new JSONArray();
    private int nextDownloadId = 1;

    public BrowserState(Context context) {
        this.context = context.getApplicationContext();
        loadAll();
    }

    // ───────────────────────── File helpers ─────────────────────────

    private File file(String name) {
        return new File(context.getFilesDir(), name);
    }

    private static String readText(File file) throws IOException {
        try (InputStream input = new FileInputStream(file)) {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[16 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            return output.toString("UTF-8");
        }
    }

    private static void writeAtomic(File target, String contents) throws IOException {
        File parent = target.getParentFile();
        if (parent != null) parent.mkdirs();
        File tmp = new File(parent, target.getName() + ".tmp");
        try (FileOutputStream output = new FileOutputStream(tmp)) {
            output.write(contents.getBytes(StandardCharsets.UTF_8));
        }
        if (!tmp.renameTo(target)) {
            try (FileOutputStream output = new FileOutputStream(target)) {
                output.write(contents.getBytes(StandardCharsets.UTF_8));
            }
            tmp.delete();
        }
    }

    // ───────────────────────── Loading / persistence ─────────────────────────

    public void loadAll() {
        loadSettings();
        loadHistory();
        loadBookmarks();
        loadDownloads();
        extensions = loadExtensions();
        loadPasswords();
    }

    public void loadSettings() {
        Settings s = new Settings();
        File f = file("settings.json");
        if (f.isFile()) {
            try {
                JSONObject o = new JSONObject(readText(f));
                s.theme = o.optString("theme", "system").trim().toLowerCase();
                s.searchUrl = o.optString("searchUrl", DEFAULT_SEARCH_URL);
                s.newTabUrl = o.optString("newTabUrl", "");
                s.showSidebar = o.optBoolean("showSidebar", true);
                s.restoreSession = o.optBoolean("restoreSession", true);
                s.adBlocking = o.optBoolean("adBlocking", true);
                s.trackerBlocking = o.optBoolean("trackerBlocking", true);
                s.httpsOnly = o.optBoolean("httpsOnly", true);
            } catch (Exception ignored) {
            }
        }
        settings = s.sanitized();
    }

    public void saveSettings() {
        try {
            writeAtomic(file("settings.json"), settings.toJson().toString());
        } catch (Exception ignored) {
        }
    }

    public void loadHistory() {
        JSONArray loaded = new JSONArray();
        File f = file("history.json");
        if (f.isFile()) {
            try {
                JSONArray raw = new JSONArray(readText(f));
                for (int i = 0; i < raw.length() && loaded.length() < MAX_HISTORY; i++) {
                    JSONObject entry = raw.optJSONObject(i);
                    if (entry == null) continue;
                    String url = entry.optString("url", "");
                    if (!isWebUrl(url)) continue;
                    loaded.put(entry);
                }
            } catch (Exception ignored) {
            }
        }
        history = loaded;
    }

    public void saveHistory() {
        try {
            writeAtomic(file("history.json"), history.toString());
        } catch (Exception ignored) {
        }
    }

    public boolean addVisit(String url, String title) {
        if (!isWebUrl(url)) return false;
        String cleanUrl = url.trim();
        String cleanTitle = title == null ? "" : title.trim();
        if (cleanTitle.isEmpty()) {
            cleanTitle = hostOf(cleanUrl);
            if (cleanTitle.isEmpty()) cleanTitle = "Untitled";
        }
        long now = System.currentTimeMillis() / 1000L;
        JSONObject first = history.optJSONObject(0);
        if (first != null && cleanUrl.equals(first.optString("url")) && cleanTitle.equals(first.optString("title"))
                && Math.abs(now - first.optLong("visitedAt", 0)) < 2) {
            return false;
        }
        JSONArray next = new JSONArray();
        try {
            JSONObject entry = new JSONObject();
            entry.put("url", cleanUrl);
            entry.put("title", cleanTitle);
            entry.put("visitedAt", now);
            next.put(entry);
            for (int i = 0; i < history.length(); i++) {
                JSONObject old = history.optJSONObject(i);
                if (old == null || cleanUrl.equals(old.optString("url"))) continue;
                if (next.length() < MAX_HISTORY) next.put(old);
            }
        } catch (JSONException ignored) {
        }
        history = next;
        saveHistory();
        return true;
    }

    public void loadBookmarks() {
        JSONArray loaded = new JSONArray();
        File f = file("bookmarks.json");
        if (f.isFile()) {
            try {
                JSONArray raw = new JSONArray(readText(f));
                for (int i = 0; i < raw.length() && loaded.length() < MAX_BOOKMARKS; i++) {
                    JSONObject entry = raw.optJSONObject(i);
                    if (entry == null) continue;
                    if (!isWebUrl(entry.optString("url", ""))) continue;
                    loaded.put(entry);
                }
            } catch (Exception ignored) {
            }
        }
        bookmarks = loaded;
    }

    public void saveBookmarks() {
        try {
            writeAtomic(file("bookmarks.json"), bookmarks.toString());
        } catch (Exception ignored) {
        }
    }

    public boolean isBookmarked(String url) {
        if (url == null) return false;
        String target = url.trim();
        for (int i = 0; i < bookmarks.length(); i++) {
            JSONObject entry = bookmarks.optJSONObject(i);
            if (entry != null && target.equals(entry.optString("url"))) return true;
        }
        return false;
    }

    /** Toggle bookmark; returns the new bookmarked state. */
    public boolean toggleBookmark(String url, String title) {
        if (!isWebUrl(url)) return false;
        String target = url.trim();
        JSONArray next = new JSONArray();
        boolean removed = false;
        for (int i = 0; i < bookmarks.length(); i++) {
            JSONObject entry = bookmarks.optJSONObject(i);
            if (entry == null) continue;
            if (target.equals(entry.optString("url"))) {
                removed = true;
                continue;
            }
            next.put(entry);
        }
        if (removed) {
            bookmarks = next;
            saveBookmarks();
            return false;
        }
        String cleanTitle = title == null ? "" : title.trim();
        if (cleanTitle.isEmpty()) {
            cleanTitle = hostOf(target);
            if (cleanTitle.isEmpty()) cleanTitle = "Untitled";
        }
        try {
            JSONObject entry = new JSONObject();
            entry.put("url", target);
            entry.put("title", cleanTitle);
            entry.put("createdAt", System.currentTimeMillis() / 1000L);
            JSONArray out = new JSONArray();
            out.put(entry);
            for (int i = 0; i < bookmarks.length() && out.length() < MAX_BOOKMARKS; i++) {
                JSONObject old = bookmarks.optJSONObject(i);
                if (old != null) out.put(old);
            }
            bookmarks = out;
        } catch (JSONException ignored) {
        }
        saveBookmarks();
        return true;
    }

    public boolean removeBookmark(String url) {
        if (url == null) return false;
        String target = url.trim();
        JSONArray next = new JSONArray();
        boolean changed = false;
        for (int i = 0; i < bookmarks.length(); i++) {
            JSONObject entry = bookmarks.optJSONObject(i);
            if (entry == null) continue;
            if (target.equals(entry.optString("url"))) {
                changed = true;
                continue;
            }
            next.put(entry);
        }
        if (changed) {
            bookmarks = next;
            saveBookmarks();
        }
        return changed;
    }

    public void loadDownloads() {
        JSONArray loaded = new JSONArray();
        int maxId = 0;
        File f = file("downloads.json");
        if (f.isFile()) {
            try {
                JSONArray raw = new JSONArray(readText(f));
                for (int i = 0; i < raw.length() && loaded.length() < MAX_DOWNLOADS; i++) {
                    JSONObject item = raw.optJSONObject(i);
                    if (item == null) continue;
                    if ("in_progress".equals(item.optString("state"))) {
                        try {
                            item.put("state", "failed");
                        } catch (JSONException ignored) {
                        }
                    }
                    maxId = Math.max(maxId, item.optInt("id", 0));
                    loaded.put(item);
                }
            } catch (Exception ignored) {
            }
        }
        downloads = loaded;
        nextDownloadId = maxId + 1;
    }

    public void saveDownloads() {
        try {
            writeAtomic(file("downloads.json"), downloads.toString());
        } catch (Exception ignored) {
        }
    }

    public static String sanitizeFilename(String name) {
        if (name == null) name = "download";
        int slash = Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\'));
        if (slash >= 0) name = name.substring(slash + 1);
        StringBuilder builder = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            if (c < 32 || c == 127 || "/\\:*?\"<>|".indexOf(c) >= 0) builder.append('_');
            else builder.append(c);
        }
        String cleaned = builder.toString().trim();
        while (cleaned.startsWith(".")) cleaned = cleaned.substring(1);
        while (cleaned.endsWith(".")) cleaned = cleaned.substring(0, cleaned.length() - 1);
        cleaned = cleaned.trim();
        if (cleaned.isEmpty()) return "download";
        return cleaned.length() > 120 ? cleaned.substring(0, 120) : cleaned;
    }

    public static String uniqueDownloadName(File dir, String suggested) {
        String filename = sanitizeFilename(suggested);
        int dot = filename.lastIndexOf('.');
        String stem = dot > 0 ? filename.substring(0, dot) : filename;
        String ext = dot > 0 ? filename.substring(dot) : "";
        String candidate = filename;
        int counter = 1;
        while (new File(dir, candidate).exists()) {
            candidate = stem + " (" + counter + ")" + ext;
            counter++;
        }
        return candidate;
    }

    public JSONObject addDownload(String url, String filename, String path, long downloadId) {
        try {
            JSONObject item = new JSONObject();
            int id = nextDownloadId++;
            item.put("id", id);
            item.put("url", url);
            item.put("filename", filename);
            item.put("path", path);
            item.put("state", "in_progress");
            item.put("startedAt", System.currentTimeMillis() / 1000L);
            item.put("finishedAt", JSONObject.NULL);
            item.put("sizeBytes", JSONObject.NULL);
            item.put("downloadId", downloadId);
            JSONArray next = new JSONArray();
            next.put(item);
            for (int i = 0; i < downloads.length() && next.length() < MAX_DOWNLOADS; i++) {
                JSONObject old = downloads.optJSONObject(i);
                if (old != null) next.put(old);
            }
            downloads = next;
            saveDownloads();
            return item;
        } catch (JSONException e) {
            return null;
        }
    }

    public boolean finishDownload(long downloadId, boolean success, long sizeBytes, String path) {
        boolean changed = false;
        for (int i = 0; i < downloads.length(); i++) {
            JSONObject item = downloads.optJSONObject(i);
            if (item == null || item.optLong("downloadId", -1) != downloadId) continue;
            try {
                item.put("state", success ? "done" : "failed");
                item.put("finishedAt", System.currentTimeMillis() / 1000L);
                if (success) {
                    if (sizeBytes >= 0) item.put("sizeBytes", sizeBytes);
                    if (path != null && !path.isEmpty()) item.put("path", path);
                }
                changed = true;
            } catch (JSONException ignored) {
            }
            break;
        }
        if (changed) saveDownloads();
        return changed;
    }

    public boolean removeDownload(int id) {
        JSONArray next = new JSONArray();
        boolean changed = false;
        for (int i = 0; i < downloads.length(); i++) {
            JSONObject item = downloads.optJSONObject(i);
            if (item == null) continue;
            if (item.optInt("id", -1) == id) {
                changed = true;
                continue;
            }
            next.put(item);
        }
        if (changed) {
            downloads = next;
            saveDownloads();
        }
        return changed;
    }

    public void clearDownloads() {
        downloads = new JSONArray();
        saveDownloads();
    }

    public JSONObject findDownload(int id) {
        for (int i = 0; i < downloads.length(); i++) {
            JSONObject item = downloads.optJSONObject(i);
            if (item != null && item.optInt("id", -1) == id) return item;
        }
        return null;
    }

    public JSONObject findDownloadByDownloadId(long downloadId) {
        for (int i = 0; i < downloads.length(); i++) {
            JSONObject item = downloads.optJSONObject(i);
            if (item != null && item.optLong("downloadId", -1) == downloadId) return item;
        }
        return null;
    }

    // ───────────────────────── Extensions ─────────────────────────

    public File extensionsDir() {
        File dir = new File(context.getFilesDir(), "extensions");
        if (!dir.isDirectory()) dir.mkdirs();
        return dir;
    }

    private Map<String, Boolean> loadExtensionStates() {
        Map<String, Boolean> states = new HashMap<>();
        File f = file("extensions.json");
        if (!f.isFile()) return states;
        try {
            JSONObject root = new JSONObject(readText(f));
            JSONObject enabled = root.optJSONObject("enabled");
            if (enabled != null) {
                java.util.Iterator<String> keys = enabled.keys();
                while (keys.hasNext()) {
                    String key = keys.next();
                    states.put(key, enabled.optBoolean(key, true));
                }
            }
        } catch (Exception ignored) {
        }
        return states;
    }

    public void saveExtensionStates() {
        try {
            JSONObject enabled = new JSONObject();
            for (Extension ext : extensions) enabled.put(ext.id, ext.enabled);
            JSONObject root = new JSONObject();
            root.put("enabled", enabled);
            writeAtomic(file("extensions.json"), root.toString());
        } catch (Exception ignored) {
        }
    }

    private static class LoadedFiles {
        List<String> names = new ArrayList<>();
        String combined = "";
    }

    private LoadedFiles loadExtensionFiles(JSONObject manifest, String key, File folder, File canonicalFolder, File canonicalRoot, long[] totalBytes) {
        LoadedFiles result = new LoadedFiles();
        JSONArray items = manifest.optJSONArray(key);
        if (items == null) return result;
        for (int i = 0; i < items.length(); i++) {
            String relative = items.optString(i, "");
            if (relative.isEmpty() || relative.startsWith("/") || relative.contains("..")) continue;
            File candidate = new File(folder, relative);
            try {
                File canonical = candidate.getCanonicalFile();
                if (!canonical.getPath().startsWith(canonicalFolder.getPath())
                        || !canonical.getPath().startsWith(canonicalRoot.getPath())) continue;
                if (!canonical.isFile() || canonical.length() > MAX_EXTENSION_FILE_BYTES) continue;
                if (totalBytes[0] + canonical.length() > MAX_EXTENSION_TOTAL_BYTES) continue;
                String content = readText(canonical);
                totalBytes[0] += content.length();
                result.names.add(relative);
                if (!result.combined.isEmpty()) result.combined += "\n";
                result.combined += content;
            } catch (Exception ignored) {
            }
        }
        return result;
    }

    public List<Extension> loadExtensions() {
        List<Extension> result = new ArrayList<>();
        File root = extensionsDir();
        Map<String, Boolean> states = loadExtensionStates();
        File canonicalRoot;
        try {
            canonicalRoot = root.getCanonicalFile();
        } catch (IOException e) {
            canonicalRoot = root;
        }
        File[] children = root.listFiles();
        if (children == null) return result;
        for (File folder : children) {
            if (!folder.isDirectory()) continue;
            String id = folder.getName();
            if (id.isEmpty() || id.length() > 64 || id.startsWith(".")) continue;
            boolean valid = true;
            for (int i = 0; i < id.length(); i++) {
                char c = id.charAt(i);
                if (!(Character.isLetterOrDigit(c) || c == '-' || c == '_' || c == '.')) {
                    valid = false;
                    break;
                }
            }
            if (!valid) continue;
            File manifestFile = new File(folder, "manifest.json");
            if (!manifestFile.isFile() || manifestFile.length() > 64 * 1024) continue;
            try {
                JSONObject manifest = new JSONObject(readText(manifestFile));
                String name = manifest.optString("name", "").trim();
                if (name.isEmpty()) continue;
                if (name.length() > 80) name = name.substring(0, 80);
                Extension ext = new Extension();
                ext.id = id;
                ext.name = name;
                ext.version = safeTrim(manifest.optString("version", "0.0"), 24);
                ext.description = safeTrim(manifest.optString("description", ""), 240);
                JSONArray matches = manifest.optJSONArray("matches");
                if (matches != null) {
                    for (int i = 0; i < matches.length(); i++) {
                        String pattern = matches.optString(i, "").trim();
                        if (!pattern.isEmpty()) ext.matches.add(pattern);
                    }
                }
                if (ext.matches.isEmpty()) ext.matches.add("<all_urls>");
                String runAt = manifest.optString("runAt", manifest.optString("run_at", "document_end"));
                ext.runAt = "document_start".equals(runAt) ? "document_start" : "document_end";
                File canonicalFolder = folder.getCanonicalFile();
                long[] totalBytes = new long[]{0};
                LoadedFiles js = loadExtensionFiles(manifest, "js", folder, canonicalFolder, canonicalRoot, totalBytes);
                LoadedFiles css = loadExtensionFiles(manifest, "css", folder, canonicalFolder, canonicalRoot, totalBytes);
                ext.jsFiles = js.names;
                ext.cssFiles = css.names;
                ext.folder = folder.getAbsolutePath();
                ext.initScript = buildExtensionScript(ext.id, ext.matches, ext.runAt, css.combined, js.combined);
                ext.enabled = states.containsKey(id) ? Boolean.TRUE.equals(states.get(id)) : true;
                result.add(ext);
            } catch (Exception ignored) {
            }
        }
        Collections.sort(result, new Comparator<Extension>() {
            @Override
            public int compare(Extension a, Extension b) {
                int byName = a.name.toLowerCase().compareToIgnoreCase(b.name.toLowerCase());
                return byName != 0 ? byName : a.id.compareTo(b.id);
            }
        });
        if (result.size() > 50) result = new ArrayList<>(result.subList(0, 50));
        return result;
    }

    public List<String> enabledExtensionScripts() {
        List<String> scripts = new ArrayList<>();
        for (Extension ext : extensions) {
            if (ext.enabled && ext.initScript != null && !ext.initScript.trim().isEmpty()) {
                scripts.add(ext.initScript);
            }
        }
        return scripts;
    }

    public void installExampleExtension() throws IOException {
        File folder = new File(extensionsDir(), "lemph-page-tools");
        folder.mkdirs();
        String manifest = "{\n" +
                "  \"name\": \"Lemph Page Tools\",\n" +
                "  \"version\": \"1.0.0\",\n" +
                "  \"description\": \"Adds a small Copy page title button to matching pages.\",\n" +
                "  \"matches\": [\"<all_urls>\"],\n" +
                "  \"js\": [\"content.js\"],\n" +
                "  \"css\": [\"content.css\"],\n" +
                "  \"runAt\": \"document_end\"\n" +
                "}\n";
        String css = "#lemph-ext-page-tools {\n" +
                "  position: fixed;\n" +
                "  right: 18px;\n" +
                "  bottom: 18px;\n" +
                "  z-index: 2147483646;\n" +
                "  padding: 8px 12px;\n" +
                "  border: 1px solid #1a73e8;\n" +
                "  border-radius: 999px;\n" +
                "  background: #ffffff;\n" +
                "  color: #1a73e8;\n" +
                "  font: 600 12px/1.2 Arial, -apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif;\n" +
                "  box-shadow: 0 2px 10px rgba(32, 33, 36, 0.22);\n" +
                "  cursor: pointer;\n" +
                "}\n" +
                "#lemph-ext-page-tools:hover { background: #e8f0fe; }\n";
        String js = "(function () {\n" +
                "  if (document.getElementById(\"lemph-ext-page-tools\")) return;\n" +
                "  function addButton() {\n" +
                "    if (document.getElementById(\"lemph-ext-page-tools\") || !document.body) return;\n" +
                "    var button = document.createElement(\"button\");\n" +
                "    button.id = \"lemph-ext-page-tools\";\n" +
                "    button.type = \"button\";\n" +
                "    button.textContent = \"Copy page title\";\n" +
                "    button.title = \"Lemph Page Tools extension\";\n" +
                "    button.addEventListener(\"click\", function (event) {\n" +
                "      event.preventDefault();\n" +
                "      event.stopPropagation();\n" +
                "      var title = document.title || location.href;\n" +
                "      var show = function (label) {\n" +
                "        button.textContent = label;\n" +
                "        window.setTimeout(function () { button.textContent = \"Copy page title\"; }, 1600);\n" +
                "      };\n" +
                "      try {\n" +
                "        if (navigator.clipboard && navigator.clipboard.writeText) {\n" +
                "          navigator.clipboard.writeText(title).then(function () { show(\"Copied title\"); }, function () { show(\"Title: \" + title.slice(0, 40)); });\n" +
                "        } else {\n" +
                "          show(\"Title: \" + title.slice(0, 40));\n" +
                "        }\n" +
                "      } catch (err) {\n" +
                "        show(\"Title: \" + title.slice(0, 40));\n" +
                "      }\n" +
                "    });\n" +
                "    document.body.appendChild(button);\n" +
                "  }\n" +
                "  if (document.readyState === \"loading\") document.addEventListener(\"DOMContentLoaded\", addButton, { once: true });\n" +
                "  else addButton();\n" +
                "})();\n";
        writeAtomic(new File(folder, "manifest.json"), manifest);
        writeAtomic(new File(folder, "content.css"), css);
        writeAtomic(new File(folder, "content.js"), js);
    }

    private static String sha256Hex(byte[] data) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] out = digest.digest(data);
        StringBuilder sb = new StringBuilder();
        for (byte b : out) sb.append(String.format("%02x", b & 0xff));
        return sb.toString();
    }

    private static String extensionChecksum(java.util.Map<String, String> files) throws Exception {
        java.util.TreeMap<String, String> sorted = new java.util.TreeMap<>(files);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (java.util.Map.Entry<String, String> entry : sorted.entrySet()) {
            out.write((entry.getKey() + "\n").getBytes(StandardCharsets.UTF_8));
            out.write((entry.getValue() + "\n").getBytes(StandardCharsets.UTF_8));
        }
        return sha256Hex(out.toByteArray());
    }

    private static boolean containsRiskyScript(String content) {
        String lower = content == null ? "" : content.toLowerCase();
        String[] needles = new String[]{"eval(", "new function", "document.cookie", "xmlhttprequest", "fetch(", "websocket(", "sendbeacon("};
        for (String needle : needles) {
            if (lower.contains(needle)) return true;
        }
        return false;
    }

    public String installStoreExtension(String rawBundle) {
        try {
            JSONObject bundle = new JSONObject(rawBundle);
            String id = safeTrim(bundle.optString("id", ""), 48);
            if (!id.matches("^[a-z0-9][a-z0-9-]{0,46}[a-z0-9]$")) throw new IllegalArgumentException("Invalid extension id.");
            String name = safeTrim(bundle.optString("name", ""), 80);
            String version = safeTrim(bundle.optString("version", ""), 24);
            String description = safeTrim(bundle.optString("description", ""), 300);
            JSONArray matches = bundle.optJSONArray("matches");
            if (name.isEmpty() || version.isEmpty() || description.isEmpty() || matches == null || matches.length() == 0) {
                throw new IllegalArgumentException("Extension bundle is missing metadata.");
            }
            String checksum = bundle.optString("checksum", "").trim().toLowerCase();
            JSONObject files = bundle.optJSONObject("files");
            if (files == null || files.length() == 0 || files.length() > 12) throw new IllegalArgumentException("Extension bundle has invalid files.");
            java.util.TreeMap<String, String> map = new java.util.TreeMap<>();
            long total = 0;
            java.util.Iterator<String> keys = files.keys();
            while (keys.hasNext()) {
                String fileName = keys.next();
                if (!fileName.matches("^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
                        || fileName.startsWith(".")
                        || !(fileName.endsWith(".json") || fileName.endsWith(".js") || fileName.endsWith(".css"))) {
                    throw new IllegalArgumentException("Unsafe extension file path.");
                }
                Object value = files.opt(fileName);
                if (!(value instanceof String)) throw new IllegalArgumentException("Extension file is not text.");
                String content = (String) value;
                if (content.length() > 512 * 1024) throw new IllegalArgumentException("Extension file is too large.");
                total += content.getBytes(StandardCharsets.UTF_8).length;
                if (total > 1024 * 1024) throw new IllegalArgumentException("Extension bundle is too large.");
                if ((fileName.endsWith(".js") || fileName.endsWith(".css")) && containsRiskyScript(content)) {
                    throw new IllegalArgumentException("Extension checker rejected risky script pattern.");
                }
                map.put(fileName, content);
            }
            String manifestText = map.get("manifest.json");
            if (manifestText == null) throw new IllegalArgumentException("Extension bundle is missing manifest.json.");
            JSONObject manifest = new JSONObject(manifestText);
            if (!name.equals(manifest.optString("name", "").trim())
                    || !version.equals(manifest.optString("version", "").trim())
                    || !description.equals(manifest.optString("description", "").trim())) {
                throw new IllegalArgumentException("Extension manifest does not match package metadata.");
            }
            JSONArray manifestMatches = manifest.optJSONArray("matches");
            if (manifestMatches == null || manifestMatches.length() != matches.length()) {
                throw new IllegalArgumentException("Extension manifest match patterns do not match.");
            }
            for (int i = 0; i < matches.length(); i++) {
                if (!matches.optString(i, "").trim().equals(manifestMatches.optString(i, "").trim())) {
                    throw new IllegalArgumentException("Extension manifest match patterns do not match.");
                }
            }
            for (String key : new String[]{"js", "css"}) {
                JSONArray items = manifest.optJSONArray(key);
                if (items == null) continue;
                for (int i = 0; i < items.length(); i++) {
                    String fileName = items.optString(i, "");
                    if (!map.containsKey(fileName)) throw new IllegalArgumentException("Extension references a missing file.");
                }
            }
            String actual = extensionChecksum(map);
            if (checksum.isEmpty() || !checksum.equals(actual)) throw new IllegalArgumentException("Extension checksum does not match.");
            File root = extensionsDir();
            root.mkdirs();
            File target = new File(root, id);
            File temp = new File(root, ".install-" + id + "-" + System.nanoTime());
            if (!temp.mkdirs()) throw new IOException("Could not create extension folder.");
            for (java.util.Map.Entry<String, String> entry : map.entrySet()) {
                writeAtomic(new File(temp, entry.getKey()), entry.getValue());
            }
            if (target.exists()) {
                File[] old = target.listFiles();
                if (old != null) for (File f : old) f.delete();
                target.delete();
            }
            if (!temp.renameTo(target)) throw new IOException("Could not finish extension install.");
            return name;
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("Could not install extension bundle.");
        }
    }

    public void reloadExtensions() {
        extensions = loadExtensions();
    }

    // ───────────────────────── URL & search helpers ─────────────────────────

    private static String safeTrim(String value, int max) {
        if (value == null) return "";
        String clean = value.trim();
        return clean.length() > max ? clean.substring(0, max) : clean;
    }

    public static String internalKind(String url) {
        if (url == null) return null;
        String raw = url.trim();
        if (raw.isEmpty()) return null;
        String lower = raw.toLowerCase();
        if (lower.startsWith(ASSET_BASE)) {
            String file = lower.substring(ASSET_BASE.length());
            if (file.startsWith("start.html") || file.startsWith("newtab")) return "newtab";
            if (file.startsWith("settings.html") || file.startsWith("settings")) return "settings";
            if (file.startsWith("history.html") || file.startsWith("history")) return "history";
            if (file.startsWith("bookmarks.html") || file.startsWith("bookmarks")) return "bookmarks";
            if (file.startsWith("downloads.html") || file.startsWith("downloads")) return "downloads";
            if (file.startsWith("extensions.html") || file.startsWith("extensions")) return "extensions";
            if (file.startsWith("passwords.html") || file.startsWith("passwords")) return "passwords";
            return null;
        }
        if (lower.startsWith("lemph://")) {
            String rest = lower.substring("lemph://".length());
            int slash = rest.indexOf('/');
            String host = slash >= 0 ? rest.substring(0, slash) : rest;
            String path = slash >= 0 ? rest.substring(slash + 1) : "";
            String key = ("localhost".equals(host) || host.isEmpty()) ? path : host;
            key = key.replaceAll("^/+|/+$", "");
            if (key.equals("newtab") || key.equals("newtab/") || key.equals("start.html") || key.equals("start")) return "newtab";
            if (key.equals("settings") || key.equals("settings.html")) return "settings";
            if (key.equals("history") || key.equals("history.html")) return "history";
            if (key.equals("bookmarks") || key.equals("bookmarks.html")) return "bookmarks";
            if (key.equals("downloads") || key.equals("downloads.html")) return "downloads";
            if (key.equals("extensions") || key.equals("extensions.html")) return "extensions";
            if (key.equals("passwords") || key.equals("passwords.html")) return "passwords";
        }
        return null;
    }

    public static String friendlyUrl(String url) {
        String kind = internalKind(url);
        if ("newtab".equals(kind)) return NEWTAB_FRIENDLY;
        if ("settings".equals(kind)) return SETTINGS_FRIENDLY;
        if ("history".equals(kind)) return HISTORY_FRIENDLY;
        if ("bookmarks".equals(kind)) return BOOKMARKS_FRIENDLY;
        if ("downloads".equals(kind)) return DOWNLOADS_FRIENDLY;
        if ("extensions".equals(kind)) return EXTENSIONS_FRIENDLY;
        if ("passwords".equals(kind)) return PASSWORDS_FRIENDLY;
        return url == null ? "" : url.trim();
    }

    public static String actualAssetUrl(String storedUrl) {
        String kind = internalKind(storedUrl);
        if (kind == null) return storedUrl == null ? "" : storedUrl.trim();
        switch (kind) {
            case "newtab": return ASSET_BASE + "start.html";
            case "settings": return ASSET_BASE + "settings.html";
            case "history": return ASSET_BASE + "history.html";
            case "bookmarks": return ASSET_BASE + "bookmarks.html";
            case "downloads": return ASSET_BASE + "downloads.html";
            case "extensions": return ASSET_BASE + "extensions.html";
            case "passwords": return ASSET_BASE + "passwords.html";
            default: return storedUrl;
        }
    }

    public static String internalTitle(String kind) {
        if ("newtab".equals(kind)) return "New Tab";
        if ("settings".equals(kind)) return "Settings";
        if ("history".equals(kind)) return "History";
        if ("bookmarks".equals(kind)) return "Bookmarks";
        if ("downloads".equals(kind)) return "Downloads";
        if ("extensions".equals(kind)) return "Extensions";
        if ("passwords".equals(kind)) return "Passwords";
        return null;
    }

    public static String omniboxText(String storedUrl) {
        String friendly = friendlyUrl(storedUrl);
        if (NEWTAB_FRIENDLY.equals(friendly)) return "";
        return friendly;
    }

    public static boolean isWebUrl(String url) {
        if (url == null) return false;
        String trimmed = url.trim();
        if (trimmed.isEmpty() || trimmed.contains(" ")) return false;
        try {
            URL parsed = new URL(trimmed);
            String protocol = parsed.getProtocol();
            return ("http".equals(protocol) || "https".equals(protocol)) && parsed.getHost() != null && !parsed.getHost().isEmpty();
        } catch (MalformedURLException e) {
            return false;
        }
    }

    public static String hostOf(String url) {
        try {
            String host = new URL(url.trim()).getHost();
            if (host == null) return "";
            return host.startsWith("www.") ? host.substring(4) : host;
        } catch (Exception e) {
            return "";
        }
    }

    public static String fallbackTitle(String storedUrl) {
        String kind = internalKind(storedUrl);
        if (kind != null) return internalTitle(kind);
        String host = hostOf(storedUrl);
        return host.isEmpty() ? "New Tab" : host;
    }

    public static String searchUrl(String template, String query) {
        String encoded;
        try {
            encoded = URLEncoder.encode(query == null ? "" : query.trim(), "UTF-8").replace("+", "%20");
        } catch (Exception e) {
            encoded = query == null ? "" : query.trim();
        }
        String tpl = template == null ? "" : template.trim();
        if (tpl.isEmpty()) tpl = DEFAULT_SEARCH_URL;
        if (tpl.contains("{query}")) return tpl.replace("{query}", encoded);
        if (tpl.contains("{searchTerms}")) return tpl.replace("{searchTerms}", encoded);
        if (tpl.contains("%s")) return tpl.replace("%s", encoded);
        return tpl + encoded;
    }

    private static String parseHostLike(String raw) {
        if (raw.isEmpty() || raw.contains(" ") || raw.contains("@") || raw.startsWith(".") || raw.endsWith(".")) return null;
        int slash = raw.indexOf('/');
        String hostPart = slash >= 0 ? raw.substring(0, slash) : raw;
        int colon = hostPart.indexOf(':');
        String hostOnly = colon >= 0 ? hostPart.substring(0, colon) : hostPart;
        String lower = hostPart.toLowerCase();
        if (lower.equals("localhost") || lower.startsWith("localhost:") || hostPart.startsWith("[::1]") || hostOnly.matches("\\d{1,3}(\\.\\d{1,3}){3}")) {
            return "http://" + raw;
        }
        if (hostOnly.contains(".")) {
            String[] labels = hostOnly.split("\\.", -1);
            boolean ok = true;
            for (String label : labels) {
                if (label.isEmpty()) {
                    ok = false;
                    break;
                }
            }
            if (ok) return "https://" + raw;
        }
        return null;
    }

    public static String normalizeInput(String raw, String searchTemplate) {
        if (raw == null) return NEWTAB_FRIENDLY;
        String trimmed = raw.trim();
        if (trimmed.isEmpty()) return NEWTAB_FRIENDLY;
        String kind = internalKind(trimmed);
        if (kind != null) return friendlyUrl(trimmed);
        if (isWebUrl(trimmed)) return trimmed;
        if (trimmed.contains(" ")) return searchUrl(searchTemplate, trimmed);
        String candidate = parseHostLike(trimmed);
        if (candidate != null && isWebUrl(candidate)) return candidate;
        return searchUrl(searchTemplate, trimmed);
    }

    public static String validateSearchUrl(String raw) {
        String value = raw == null ? "" : raw.trim();
        if (value.isEmpty()) throw new IllegalArgumentException("Search URL cannot be empty.");
        if (!value.contains("{query}") && !value.contains("{searchTerms}") && !value.contains("%s")) {
            throw new IllegalArgumentException("Search URL must include {query} where the search terms go.");
        }
        String sample = value.replace("{query}", "test").replace("{searchTerms}", "test").replace("%s", "test");
        if (!isWebUrl(sample)) throw new IllegalArgumentException("Search URL must be a valid http:// or https:// address.");
        return value;
    }

    public static String validateNewTabUrl(String raw) {
        String value = raw == null ? "" : raw.trim();
        if (value.isEmpty()) return "";
        String kind = internalKind(value);
        if (kind != null) return friendlyUrl(value);
        if (isWebUrl(value)) return value;
        String candidate = parseHostLike(value);
        if (candidate != null && isWebUrl(candidate)) return candidate;
        throw new IllegalArgumentException("New tab page must be a valid web address, or empty for the Lemph Search page.");
    }

    public static String normalizeStoredTabUrl(String raw, Settings settings) {
        String trimmed = raw == null ? "" : raw.trim();
        if (internalKind(trimmed) != null) return friendlyUrl(trimmed);
        if (isWebUrl(trimmed)) return settings.httpsOnly ? upgradeToHttps(trimmed) : trimmed;
        if (trimmed.isEmpty() || trimmed.startsWith("about:")) return normalizeStoredTabUrl(settings.newTabStoredUrl(), settings);
        String normalized = normalizeInput(trimmed, settings.searchUrl);
        return settings.httpsOnly && isWebUrl(normalized) ? upgradeToHttps(normalized) : normalized;
    }

    /// Encrypt-in-transit private search page: query lives only in the URL fragment.
    public static String privateSearchUrl(String query) {
        try {
            return "https://lemph.stary.lol/search#q=" + URLEncoder.encode(query == null ? "" : query.trim(), "UTF-8");
        } catch (Exception e) {
            return "https://lemph.stary.lol/search#q=" + (query == null ? "" : query.trim());
        }
    }

    public static String privateSearchFromUrl(String raw) {
        if (raw == null) return null;
        try {
            URL parsed = new URL(raw.trim());
            String protocol = parsed.getProtocol();
            if (!"http".equals(protocol) && !"https".equals(protocol)) return null;
            String host = parsed.getHost();
            if (host == null) return null;
            host = host.toLowerCase();
            if (!"lemph.stary.lol".equals(host) && !host.endsWith(".lemph.stary.lol")) return null;
            String path = parsed.getPath();
            if (path == null) path = "";
            path = path.replaceAll("/+$", "");
            if (!"/search".equals(path) && !path.isEmpty()) return null;
            String query = parsed.getQuery();
            String q = "";
            StringBuilder extra = new StringBuilder();
            if (query != null && !query.isEmpty()) {
                Uri uri = Uri.parse("https://lemph.stary.lol/?" + query);
                String value = uri.getQueryParameter("q");
                if (value != null) q = value.trim();
                String[] keys = new String[]{"tab", "source", "sort", "page"};
                for (String key : keys) {
                    String val = uri.getQueryParameter(key);
                    if (val != null && !val.isEmpty() && extra.indexOf(key + "=") < 0) {
                        try {
                            extra.append("&").append(key).append("=").append(URLEncoder.encode(val, "UTF-8"));
                        } catch (Exception ignored) {
                        }
                    }
                }
            }
            if (q.isEmpty()) return "https://lemph.stary.lol/#private=1";
            return "https://lemph.stary.lol/search#q=" + URLEncoder.encode(q, "UTF-8") + extra;
        } catch (Exception e) {
            return null;
        }
    }

    public static String normalizePrivateInput(String raw) {
        String trimmed = raw == null ? "" : raw.trim();
        if (trimmed.isEmpty()) return NEWTAB_FRIENDLY;
        String kind = internalKind(trimmed);
        if (kind != null) return friendlyUrl(trimmed);
        if (isWebUrl(trimmed)) {
            String privateUrl = privateSearchFromUrl(trimmed);
            return privateUrl != null ? privateUrl : trimmed;
        }
        String hostLike = parseHostLike(trimmed);
        if (hostLike != null) {
            String privateUrl = privateSearchFromUrl(hostLike);
            return privateUrl != null ? privateUrl : hostLike;
        }
        return privateSearchUrl(trimmed);
    }

    private static final String[] AD_HOSTS = new String[]{
        "doubleclick.net", "googlesyndication.com", "googleadservices.com", "adservice.google.com",
        "amazon-adsystem.com", "adnxs.com", "rubiconproject.com", "pubmatic.com", "openx.net",
        "casalemedia.com", "3lift.com", "smartadserver.com", "sharethrough.com", "teads.tv",
        "spotxchange.com", "spotx.tv", "connatix.com", "vidazoo.com", "exoclick.com",
        "juicyads.com", "popads.net", "propellerads.com", "adroll.com", "criteo.com", "criteo.net",
        "taboola.com", "outbrain.com", "revcontent.com", "mgid.com", "zergnet.com", "yieldmo.com",
        "moatads.com", "adsrvr.org", "springserve.com", "tremorhub.com", "districtm.io",
        "loopme.me", "appnexus.com", "adform.net", "360yield.com", "gumgum.com", "media.net",
        "yieldlab.net", "improvedigital.com", "spotx.com", "bidswitch.net", "tremorvideo.com"
    };
    private static final String[] TRACKER_HOSTS = new String[]{
        "google-analytics.com", "googletagmanager.com", "googletagservices.com", "analytics.google.com",
        "facebook.net", "connect.facebook.net", "pixel.facebook.com", "scorecardresearch.com",
        "quantserve.com", "quantcount.com", "hotjar.com", "mixpanel.com", "segment.io", "segment.com",
        "amplitude.com", "fullstory.com", "clarity.ms", "mouseflow.com", "luckyorange.com",
        "heap.io", "heapanalytics.com", "newrelic.com", "nr-data.net", "branch.io", "adjust.com",
        "appsflyer.com", "kochava.com", "chartbeat.com", "parsely.com", "hubspot.com",
        "hs-analytics.net", "hs-scripts.com", "marketo.com", "munchkin.marketo.net", "pardot.com",
        "omtrdc.net", "demdex.net", "everesttech.net", "mc.yandex.ru", "statcounter.com",
        "analytics.twitter.com", "ads-twitter.com", "ct.pinterest.com", "sc-static.net",
        "tr.snapchat.com", "bugfender.com", "logrocket.com", "smartlook.com"
    };

    private static boolean hostInList(String host, String[] domains) {
        for (String domain : domains) {
            if (host.equals(domain) || (host.length() > domain.length() && host.endsWith("." + domain))) return true;
        }
        return false;
    }

    private static boolean isLocalHost(String host) {
        return "localhost".equals(host) || "127.0.0.1".equals(host) || "::1".equals(host) || "[::1]".equals(host);
    }

    public static String upgradeToHttps(String url) {
        if (url == null) return "";
        String trimmed = url.trim();
        try {
            URL parsed = new URL(trimmed);
            if (!"http".equalsIgnoreCase(parsed.getProtocol())) return parsed.toString();
            String host = parsed.getHost();
            if (host == null || isLocalHost(host)) return parsed.toString();
            URL upgraded = new URL("https", parsed.getHost(), parsed.getPort(), parsed.getFile());
            return upgraded.toString();
        } catch (Exception e) {
            return trimmed;
        }
    }

    public static boolean shouldBlockUrl(String rawUrl, Settings settings) {
        if (settings == null || (!settings.adBlocking && !settings.trackerBlocking)) return false;
        try {
            URL parsed = new URL(rawUrl);
            String protocol = parsed.getProtocol();
            if (!"http".equals(protocol) && !"https".equals(protocol)) return false;
            String host = parsed.getHost();
            if (host == null) return false;
            host = host.toLowerCase();
            if (isLocalHost(host)) return false;
            if (settings.trackerBlocking && hostInList(host, TRACKER_HOSTS)) return true;
            if (settings.adBlocking && hostInList(host, AD_HOSTS)) return true;
        } catch (Exception ignored) {
        }
        return false;
    }

    // ───────────────────────── Password vault ─────────────────────────

    private static String hexEncode(byte[] data) {
        StringBuilder sb = new StringBuilder();
        for (byte b : data) sb.append(String.format("%02x", b & 0xff));
        return sb.toString();
    }

    private static byte[] hexDecode(String text) {
        if (text == null) return null;
        String clean = text.trim();
        if (clean.length() % 2 != 0) return null;
        byte[] out = new byte[clean.length() / 2];
        for (int i = 0; i < out.length; i++) {
            int hi = Character.digit(clean.charAt(i * 2), 16);
            int lo = Character.digit(clean.charAt(i * 2 + 1), 16);
            if (hi < 0 || lo < 0) return null;
            out[i] = (byte) ((hi << 4) | lo);
        }
        return out;
    }

    public static String normalizeOrigin(String raw) {
        if (raw == null) return "";
        String trimmed = raw.trim();
        if (trimmed.isEmpty() || trimmed.contains(" ")) return "";
        String candidate = trimmed.contains("://") ? trimmed : "https://" + trimmed;
        try {
            URL parsed = new URL(candidate);
            String scheme = parsed.getProtocol().toLowerCase();
            if (!"http".equals(scheme) && !"https".equals(scheme)) return "";
            String host = parsed.getHost();
            if (host == null || host.isEmpty()) return "";
            host = host.toLowerCase();
            if (host.startsWith("www.")) host = host.substring(4);
            int port = parsed.getPort();
            return scheme + "://" + host + (port > 0 ? ":" + port : "");
        } catch (Exception e) {
            return "";
        }
    }

    public static String originKey(String raw) {
        String origin = normalizeOrigin(raw);
        if (origin.isEmpty()) return "";
        try {
            URL parsed = new URL(origin);
            String scheme = parsed.getProtocol().toLowerCase();
            String host = parsed.getHost();
            if (host == null) return "";
            if (host.startsWith("www.")) host = host.substring(4);
            int port = parsed.getPort();
            return scheme + "://" + host + (port > 0 ? ":" + port : "");
        } catch (Exception e) {
            return "";
        }
    }

    private byte[] loadOrCreateVaultKey(boolean create) throws Exception {
        File keyFile = file("passwords.key");
        if (keyFile.isFile()) {
            byte[] decoded = hexDecode(readText(keyFile));
            if (decoded != null && decoded.length == 32) return decoded;
        }
        if (!create) return null;
        byte[] key = new byte[32];
        new SecureRandom().nextBytes(key);
        writeAtomic(keyFile, hexEncode(key));
        try {
            keyFile.setReadable(false, false);
            keyFile.setReadable(true, true);
            keyFile.setWritable(true, true);
        } catch (Exception ignored) {
        }
        return key;
    }

    private JSONObject encryptVault(byte[] key, byte[] plaintext) throws Exception {
        byte[] iv = new byte[12];
        new SecureRandom().nextBytes(iv);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, iv));
        byte[] encrypted = cipher.doFinal(plaintext);
        JSONObject envelope = new JSONObject();
        envelope.put("version", 1);
        envelope.put("nonce", hexEncode(iv));
        envelope.put("data", hexEncode(encrypted));
        return envelope;
    }

    private byte[] decryptVault(byte[] key, JSONObject envelope) throws Exception {
        byte[] iv = hexDecode(envelope.optString("nonce", ""));
        byte[] data = hexDecode(envelope.optString("data", ""));
        if (iv == null || iv.length != 12 || data == null) throw new IllegalArgumentException("Invalid vault data.");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, iv));
        return cipher.doFinal(data);
    }

    public void loadPasswords() {
        JSONArray loaded = new JSONArray();
        File f = file("passwords.json");
        if (f.isFile()) {
            try {
                byte[] key = loadOrCreateVaultKey(false);
                if (key != null) {
                    JSONObject envelope = new JSONObject(readText(f));
                    byte[] plain = decryptVault(key, envelope);
                    JSONArray raw = new JSONArray(new String(plain, StandardCharsets.UTF_8));
                    for (int i = 0; i < raw.length() && loaded.length() < 500; i++) {
                        JSONObject entry = raw.optJSONObject(i);
                        if (entry == null) continue;
                        if (entry.optString("id", "").isEmpty()
                                || entry.optString("origin", "").isEmpty()
                                || entry.optString("password", "").isEmpty()) continue;
                        loaded.put(entry);
                    }
                }
            } catch (Exception ignored) {
            }
        }
        passwords = loaded;
    }

    public void persistPasswords() throws Exception {
        byte[] key = loadOrCreateVaultKey(true);
        JSONObject envelope = encryptVault(key, passwords.toString().getBytes(StandardCharsets.UTF_8));
        writeAtomic(file("passwords.json"), envelope.toString());
    }

    public String savePasswordEntry(JSONObject raw) throws Exception {
        String origin = normalizeOrigin(raw.optString("origin", ""));
        if (origin.isEmpty()) throw new IllegalArgumentException("Enter a valid site address such as https://example.com.");
        String username = safeTrim(raw.optString("username", ""), 160);
        String password = raw.optString("password", "");
        if (password.length() > 512) password = password.substring(0, 512);
        if (username.isEmpty() || password.isEmpty()) throw new IllegalArgumentException("Username and password are required.");
        String site = safeTrim(raw.optString("site", ""), 120);
        String notes = safeTrim(raw.optString("notes", ""), 600);
        String requestedId = safeTrim(raw.optString("id", ""), 64);
        long now = System.currentTimeMillis() / 1000L;
        JSONObject existing = null;
        for (int i = 0; i < passwords.length(); i++) {
            JSONObject item = passwords.optJSONObject(i);
            if (item != null && !requestedId.isEmpty() && requestedId.equals(item.optString("id", ""))) {
                existing = item;
                break;
            }
        }
        String notice;
        if (existing != null) {
            existing.put("origin", origin);
            existing.put("site", site.isEmpty() ? existing.optString("site", "") : site);
            existing.put("username", username);
            existing.put("password", password);
            existing.put("notes", notes);
            existing.put("updatedAt", now);
            notice = "Password updated.";
        } else {
            String id = "p" + now;
            int suffix = 1;
            while (passwordIdExists(id)) { id = "p" + now + "-" + suffix; suffix++; }
            JSONObject entry = new JSONObject();
            entry.put("id", id);
            entry.put("origin", origin);
            entry.put("site", site.isEmpty() ? hostOf(origin) : site);
            entry.put("username", username);
            entry.put("password", password);
            entry.put("notes", notes);
            entry.put("createdAt", now);
            entry.put("updatedAt", now);
            entry.put("lastUsedAt", 0);
            passwords.put(entry);
            notice = "Password saved.";
        }
        persistPasswords();
        return notice;
    }

    private boolean passwordIdExists(String id) {
        for (int i = 0; i < passwords.length(); i++) {
            JSONObject item = passwords.optJSONObject(i);
            if (item != null && id.equals(item.optString("id", ""))) return true;
        }
        return false;
    }

    public void deletePasswordEntry(String id) throws Exception {
        JSONArray next = new JSONArray();
        for (int i = 0; i < passwords.length(); i++) {
            JSONObject item = passwords.optJSONObject(i);
            if (item != null && !id.equals(item.optString("id", ""))) next.put(item);
        }
        passwords = next;
        persistPasswords();
    }

    public JSONObject findPasswordForUrl(String url) {
        String key = originKey(url);
        if (key.isEmpty()) return null;
        for (int i = 0; i < passwords.length(); i++) {
            JSONObject item = passwords.optJSONObject(i);
            if (item != null && key.equals(originKey(item.optString("origin", "")))) {
                try {
                    item.put("lastUsedAt", System.currentTimeMillis() / 1000L);
                    persistPasswords();
                } catch (Exception ignored) {
                }
                return item;
            }
        }
        return null;
    }

    // ───────────────────────── Extension pattern/script compiler ─────────────────────────

    private static String escapeRegexLiteral(String text) {
        StringBuilder out = new StringBuilder();
        String special = "\\.+?()|[]{}^$";
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (special.indexOf(c) >= 0) out.append('\\');
            out.append(c);
        }
        return out.toString();
    }

    private static String wildcardToRegex(String text) {
        String[] parts = text.split("\\*", -1);
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            if (i > 0) out.append(".*");
            out.append(escapeRegexLiteral(parts[i]));
        }
        return out.toString();
    }

    public static String matchPatternToRegex(String pattern) {
        String parsed = pattern == null ? "" : pattern.trim();
        if (parsed.isEmpty() || parsed.equals("<all_urls>")) return "^https?://.*$";
        String scheme;
        String rest;
        int sep = parsed.indexOf("://");
        if (sep >= 0) {
            scheme = parsed.substring(0, sep);
            rest = parsed.substring(sep + 3);
        } else {
            scheme = "*";
            rest = parsed;
        }
        String schemeRe;
        if (scheme.equals("*")) schemeRe = "https?";
        else if (scheme.equals("http")) schemeRe = "http";
        else if (scheme.equals("https")) schemeRe = "https";
        else return "^" + wildcardToRegex(scheme) + "$";
        int slash = rest.indexOf('/');
        String host = slash >= 0 ? rest.substring(0, slash) : rest;
        String path = slash >= 0 ? rest.substring(slash) : "/*";
        String hostRe;
        if (host.equals("*")) hostRe = "[^/]+";
        else if (host.startsWith("*.")) hostRe = "(?:[^/]+\\.)?" + wildcardToRegex(host.substring(2));
        else hostRe = wildcardToRegex(host);
        String pathRe = path.isEmpty() ? ".*" : wildcardToRegex(path);
        return "^" + schemeRe + "://" + hostRe + pathRe + "$";
    }

    private static String buildExtensionScript(String id, List<String> matches, String runAt, String cssSource, String jsSource) {
        if ((cssSource == null || cssSource.trim().isEmpty()) && (jsSource == null || jsSource.trim().isEmpty())) return "";
        JSONArray regexes = new JSONArray();
        for (String match : matches) regexes.put(matchPatternToRegex(match));
        String patternsJson = regexes.toString();
        String cssJson = JSONObject.quote(cssSource == null ? "" : cssSource);
        String idJson = JSONObject.quote(id);
        boolean runStart = "document_start".equals(runAt);
        return "(function () {\n" +
                "  var id = " + idJson + ";\n" +
                "  var patterns = " + patternsJson + ";\n" +
                "  var href = String(location.href);\n" +
                "  var matched = false;\n" +
                "  for (var i = 0; i < patterns.length; i++) {\n" +
                "    try { if (new RegExp(patterns[i]).test(href)) { matched = true; break; } } catch (err) {}\n" +
                "  }\n" +
                "  if (!matched) return;\n" +
                "  function injectCss() {\n" +
                "    var css = " + cssJson + ";\n" +
                "    if (!css) return;\n" +
                "    if (document.querySelector('style[data-lemph-extension=\"' + id + '\"]')) return;\n" +
                "    var style = document.createElement('style');\n" +
                "    style.setAttribute('data-lemph-extension', id);\n" +
                "    style.textContent = css;\n" +
                "    (document.head || document.documentElement).appendChild(style);\n" +
                "  }\n" +
                "  function runJs() {\n" +
                (jsSource == null ? "" : jsSource) + "\n" +
                "  }\n" +
                "  function start() {\n" +
                "    injectCss();\n" +
                "    try { runJs(); } catch (err) { try { console.error('Lemph extension \"' + id + '\" error', err); } catch (e) {} }\n" +
                "  }\n" +
                "  if (" + (runStart ? "true" : "false") + ") {\n" +
                "    try { start(); } catch (err) {}\n" +
                "  } else if (document.readyState === 'loading') {\n" +
                "    document.addEventListener('DOMContentLoaded', start, { once: true });\n" +
                "  } else {\n" +
                "    start();\n" +
                "  }\n" +
                "})();";
    }

    // ───────────────────────── Session helpers ─────────────────────────

    public JSONObject loadSession() {
        File f = file("session.json");
        if (!f.isFile()) return null;
        try {
            return new JSONObject(readText(f));
        } catch (Exception e) {
            return null;
        }
    }

    public void saveSession(JSONArray tabs, int activeIndex) {
        try {
            JSONObject session = new JSONObject();
            session.put("tabs", tabs);
            session.put("active", Math.max(0, activeIndex));
            writeAtomic(file("session.json"), session.toString());
        } catch (Exception ignored) {
        }
    }
}

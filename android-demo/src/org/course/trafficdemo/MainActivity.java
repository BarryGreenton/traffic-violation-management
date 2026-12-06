package org.course.trafficdemo;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.text.InputType;
import android.view.Gravity;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URI;

public final class MainActivity extends Activity {
    private static final int PICK = 101;
    private static final int SAVE = 102;
    private WebView web;
    private URI origin;
    private ValueCallback<Uri[]> picker;
    private PendingFile pendingFile;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        showConnection();
    }

    private int dp(float size) { return (int) (size * getResources().getDisplayMetrics().density); }

    private void showConnection() {
        if (web != null) {
            setContentView(new LinearLayout(this));
            web.destroy();
            web = null;
        }
        LinearLayout screen = new LinearLayout(this);
        screen.setBackgroundColor(Color.rgb(237, 242, 242));
        screen.setOrientation(LinearLayout.VERTICAL);
        screen.setGravity(Gravity.CENTER_VERTICAL);
        screen.setPadding(dp(24), dp(16), dp(24), dp(16));
        TextView heading = new TextView(this);
        heading.setText("交通违章管理");
        heading.setTextColor(Color.rgb(21, 52, 60));
        heading.setTextSize(29);
        screen.addView(heading);
        TextView help = new TextView(this);
        help.setText("车主与交警演示入口\n与运行后端的电脑连接到同一局域网，再填写后端地址。");
        help.setPadding(0, dp(10), 0, dp(10));
        screen.addView(help);
        EditText address = new EditText(this);
        address.setSingleLine();
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        address.setHint("http://192.168.1.8:8000");
        address.setText(getPreferences(0).getString("destination", ""));
        screen.addView(address);
        Button start = new Button(this);
        start.setText("连接并打开系统");
        start.setOnClickListener(view -> {
            try {
                origin = cleanOrigin(address.getText().toString());
                getPreferences(0).edit().putString("destination", origin.toString()).apply();
                showApp();
            } catch (Exception invalid) { toast("请输入完整的 HTTP(S) 局域网服务地址"); }
        });
        screen.addView(start);
        setContentView(screen);
    }

    private static URI cleanOrigin(String address) throws Exception {
        URI candidate = new URI(address.trim());
        String scheme = candidate.getScheme();
        String host = candidate.getHost();
        if (host == null || !("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme))
            || candidate.getUserInfo() != null || candidate.getQuery() != null || candidate.getFragment() != null
            || !candidate.getPath().matches("/?")) throw new IllegalArgumentException();
        if ("http".equalsIgnoreCase(scheme) && !host.matches(
                "(127|10)\\.[0-9.]+|192\\.168\\.[0-9.]+|172\\.(1[6-9]|2[0-9]|3[01])\\.[0-9.]+")) {
            throw new IllegalArgumentException();
        }
        return new URI(scheme, null, host, candidate.getPort(), null, null, null);
    }

    private void showApp() {
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(true);
        web.addJavascriptInterface(new Downloads(), "TrafficDemo");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if ("blob".equals(uri.getScheme())) return false;
                if (origin.getHost().equalsIgnoreCase(uri.getHost()) &&
                    origin.getPort() == uri.getPort() && origin.getScheme().equalsIgnoreCase(uri.getScheme())) return false;
                if (request.hasGesture() && ("https".equals(uri.getScheme()) || "geo".equals(uri.getScheme()))) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
                    catch (ActivityNotFoundException error) { toast("设备没有可打开此链接的应用"); }
                }
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> response, FileChooserParams parameters) {
                if (picker != null) picker.onReceiveValue(null);
                picker = response;
                Intent selector = parameters.createIntent();
                Intent chooser = Intent.createChooser(selector, "选择证据附件");
                for (String type : parameters.getAcceptTypes()) {
                    if (type.startsWith("image/")) {
                        chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{new Intent(MediaStore.ACTION_IMAGE_CAPTURE)});
                        break;
                    }
                }
                try { startActivityForResult(chooser, PICK); }
                catch (ActivityNotFoundException error) { picker.onReceiveValue(null); picker = null; }
                return true;
            }
        });
        setContentView(web);
        web.loadUrl(origin + "/#/pages/index/index");
    }

    @Override public void onBackPressed() {
        if (web == null) super.onBackPressed();
        else if (web.canGoBack()) web.goBack();
        else showConnection();
    }

    @Override protected void onActivityResult(int request, int code, Intent result) {
        super.onActivityResult(request, code, result);
        if (request == PICK && picker != null) {
            Uri[] values = WebChromeClient.FileChooserParams.parseResult(code, result);
            if (values == null && code == RESULT_OK && result != null && result.getExtras() != null) {
                Object captured = result.getExtras().get("data");
                if (captured instanceof Bitmap) {
                    try (FileOutputStream stream = new FileOutputStream(new File(getCacheDir(), "capture.jpg"))) {
                        ((Bitmap) captured).compress(Bitmap.CompressFormat.JPEG, 90, stream);
                        values = new Uri[]{CameraPreviewProvider.URI};
                    } catch (Exception failure) { toast("无法读取拍摄的附件"); }
                }
            }
            picker.onReceiveValue(values);
            picker = null;
        } else if (request == SAVE) {
            PendingFile file = pendingFile;
            pendingFile = null;
            if (code == RESULT_OK && result != null && result.getData() != null && file != null) {
                new Thread(() -> download(file, result.getData())).start();
            }
        }
    }

    private void download(PendingFile file, Uri target) {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) file.url.toURL().openConnection();
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(8000);
            connection.setReadTimeout(15000);
            connection.setRequestProperty("Authorization", "Bearer " + file.token);
            if (connection.getResponseCode() != 200) throw new IllegalStateException();
            try (InputStream data = connection.getInputStream(); OutputStream output = getContentResolver().openOutputStream(target)) {
                if (output == null) throw new IllegalStateException();
                byte[] buffer = new byte[8192];
                int count;
                long bytes = 0;
                while ((count = data.read(buffer)) >= 0) {
                    bytes += count;
                    if (bytes > 25L * 1024 * 1024) throw new IllegalStateException();
                    output.write(buffer, 0, count);
                }
            }
            toast("文件已保存");
        } catch (Exception failure) { toast("未能保存文件，请检查网络和登录状态"); }
        finally { if (connection != null) connection.disconnect(); }
    }

    private void toast(String message) {
        runOnUiThread(() -> Toast.makeText(this, message, Toast.LENGTH_SHORT).show());
    }

    private static final class PendingFile {
        final URI url;
        final String token;
        PendingFile(URI url, String token) { this.url = url; this.token = token; }
    }

    public final class Downloads {
        @JavascriptInterface public void saveFile(String path, String filename, String mime, String token) {
            if (!path.startsWith("/api/") || path.contains("..") || origin == null) return;
            final PendingFile download;
            try {
                download = new PendingFile(URI.create(origin + path), token);
            } catch (IllegalArgumentException invalid) { return; }
            runOnUiThread(() -> {
                if (pendingFile != null) return;
                Intent target = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                target.addCategory(Intent.CATEGORY_OPENABLE);
                target.setType(mime);
                target.putExtra(Intent.EXTRA_TITLE, filename);
                pendingFile = download;
                try { startActivityForResult(target, SAVE); }
                catch (ActivityNotFoundException error) { pendingFile = null; toast("系统文件选择器不可用"); }
            });
        }
    }
}

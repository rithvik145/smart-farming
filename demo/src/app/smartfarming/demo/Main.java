package app.smartfarming.demo;

import android.Manifest;
import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.speech.tts.TextToSpeech;
import android.webkit.*;
import java.util.Locale;

/** Shows the bundled demo page, and lends it the camera, location and voice. */
public class Main extends Activity {
  static final String HOST = "app.smartfarming.local";
  WebView web; TextToSpeech tts; volatile boolean ttsReady;
  ValueCallback<Uri[]> files; Uri shot; GeolocationPermissions.Callback geo; String geoOrigin;

  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    getWindow().setStatusBarColor(0xFF1F6B3A);
    tts = new TextToSpeech(this, s -> ttsReady = s == TextToSpeech.SUCCESS);
    web = new WebView(this);
    web.setBackgroundColor(0xFF1F6B3A);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setGeolocationEnabled(true); s.setAllowFileAccess(false);
    web.addJavascriptInterface(new Object() {
      @JavascriptInterface public boolean speak(String text, String lang) {
        Locale l = new Locale(lang, "IN");
        if (!ttsReady || tts.isLanguageAvailable(l) < TextToSpeech.LANG_AVAILABLE) return false;
        tts.setLanguage(l); tts.setSpeechRate(0.9f);
        return tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "a") == TextToSpeech.SUCCESS;
      }
      @JavascriptInterface public boolean dark() {
        return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
      }
    }, "Phone");
    web.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !HOST.equals(r.getUrl().getHost()); }
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
        if (!HOST.equals(r.getUrl().getHost())) return null;
        String p = r.getUrl().getLastPathSegment();
        try { return new WebResourceResponse(p.endsWith(".js") ? "text/javascript" : "text/html", "utf-8", getAssets().open(p)); }
        catch (Exception e) { return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null, null); }
      }
    });
    web.setWebChromeClient(new WebChromeClient() {
      @Override public void onGeolocationPermissionsShowPrompt(String o, GeolocationPermissions.Callback c) {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { c.invoke(o, true, false); return; }
        geo = c; geoOrigin = o;
        requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, 1);
      }
      @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> c, FileChooserParams p) {
        if (files != null) files.onReceiveValue(null);
        files = c; shot = null;
        Intent pick = Intent.createChooser(new Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE), null);
        if (Build.VERSION.SDK_INT >= 29) try {
          ContentValues cv = new ContentValues();
          cv.put(MediaStore.Images.Media.DISPLAY_NAME, "farm_" + System.currentTimeMillis() + ".jpg");
          cv.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
          shot = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
          pick.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, shot)
              .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION)});
        } catch (Exception e) { shot = null; }
        try { startActivityForResult(pick, 2); return true; } catch (Exception e) { files = null; return false; }
      }
    });
    setContentView(web);
    web.loadUrl("https://" + HOST + "/index.html");
  }

  @Override public void onRequestPermissionsResult(int q, String[] p, int[] r) {
    boolean ok = false; for (int x : r) ok |= x == PackageManager.PERMISSION_GRANTED;
    if (geo != null) { geo.invoke(geoOrigin, ok, false); geo = null; }
  }

  @Override protected void onActivityResult(int q, int code, Intent d) {
    if (q != 2) return;
    Uri picked = d == null ? null : d.getData();
    Uri use = code != RESULT_OK ? null : picked != null ? picked : shot;
    if (shot != null && use != shot) getContentResolver().delete(shot, null, null); // remove the unused empty entry
    if (files != null) files.onReceiveValue(use == null ? null : new Uri[]{use});
    files = null;
  }

  @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); web.evaluateJavascript("look()", null); }
  @Override public void onBackPressed() {
    web.evaluateJavascript("goBack()", v -> { if (!"true".equals(v)) finish(); });
  }
  @Override protected void onDestroy() { tts.shutdown(); super.onDestroy(); }
}

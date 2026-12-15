/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.uitune.tile;

import de.vw.mib.appadapter.appconnecttiles.component.AppConnectTileApiListener;
import de.vw.mib.cio.framework.CioIntentVisualization;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;

/**
 * Patch 1a. Step 1: while CarPlay is the App-Connect connection, the small
 * tile's device-name line shows "Title - Artist" from the iAP2 now-playing PPS.
 * Step 2: the tile header shows the playing app (PlaybackAppName).
 * Step 4: the stock media tile shows CarPlay (MediaTile), fed from this
 * thread, which also starts the map tile starter (MapTile) when patch 1b is installed.
 * Status goes to /ramdisk/uitune-p1a.status.
 * Any failure falls back to the stock values. Java 1.4 APIs only (J9).
 */
public final class NowPlayingTile implements Runnable {
    static final String PPS = "/ramdisk/pps/iap2/nowplaying";
    static final String STATUS = "/ramdisk/uitune-p1a.status";
    static final int CARPLAY = 4; /* raw ASL connection method; the stock listener maps it to model value 2 */
    static final int MAX_TEXT = 120, MAX_APP = 40;

    private static final Object LOCK = new Object();
    private static final Object WAKE = new Object();
    private static final AppConnectTileApiListener[] LISTENERS = new AppConnectTileApiListener[4];
    private static int listenerCount, headerType = -1;
    static int method = -1; /* package-visible for the host test */
    private static String device, playing;
    static String app; /* null unless a CarPlay track is known */
    private static String pushed; /* last text handed to the model */
    private static String headerShown; /* app name the header was last refreshed for */
    private static boolean started;
    private static int wraps, headerReads, refreshes, errors;
    private static String lastError;

    private NowPlayingTile() {}

    /** Hook: first instruction of AppConnectTileApiListener.updateCurrentDeviceName. */
    public static String name(AppConnectTileApiListener listener, String realName) {
        try {
            synchronized (LOCK) {
                register(listener);
                device = realName;
                return pushed = shown();
            }
        } catch (Throwable t) {
            return realName;
        }
    }

    /** Hook: first instruction of AppConnectTileApiListener.updateCurrentConnectionMethod. */
    public static void method(AppConnectTileApiListener listener, int raw) {
        try {
            synchronized (LOCK) {
                register(listener);
                method = raw;
            }
        } catch (Throwable t) { /* stock path continues */ }
    }

    /** Hook: first instruction of AppConnectTileApiListener._mda_setHeaderVisualization. */
    public static void headerType(AppConnectTileApiListener listener, int type) {
        try {
            synchronized (LOCK) {
                register(listener);
                headerType = type;
            }
        } catch (Throwable t) { /* stock path continues */ }
    }

    /** Hook: before every return of AppConnectTileSmediaCioVisualizationService.getVisualizationByIndex. */
    public static CioIntentVisualization header(CioIntentVisualization v, int index) {
        /* 1 AppConnectTileHeader, 3 CarPlayTileHeader */
        if (v == null || (index != 1 && index != 3)) return v;
        synchronized (LOCK) { wraps++; }
        return new HeaderVisualization(v);
    }

    /** The app name for the header, or null for the stock text. */
    static String headerText() {
        synchronized (LOCK) {
            headerReads++;
            return method == CARPLAY ? app : null;
        }
    }

    static String shown() {
        return method != CARPLAY || playing == null ? device : playing;
    }

    /** Starts the thread once; from any hook. */
    static void start() {
        synchronized (LOCK) {
            if (started) return;
            started = true;
        }
        Thread t = new Thread(new NowPlayingTile(), "UITuneNowPlayingTile");
        t.setDaemon(true);
        t.start();
        MapTile.start();
    }

    /** Ends the current wait early (audio source changed). */
    static void wake() {
        synchronized (WAKE) { WAKE.notify(); }
    }

    static boolean carplay() {
        synchronized (LOCK) { return method == CARPLAY; }
    }

    private static void register(AppConnectTileApiListener listener) {
        int i;
        for (i = 0; i < listenerCount; i++) if (LISTENERS[i] == listener) break;
        if (i == listenerCount && listenerCount < LISTENERS.length) LISTENERS[listenerCount++] = listener;
        start();
    }

    public void run() {
        for (int tick = 0;; tick++) {
            try {
                synchronized (WAKE) { WAKE.wait(1000); }
            } catch (InterruptedException stop) { return; }
            AppConnectTileApiListener[] targets = null;
            AppConnectTileApiListener header = null;
            String name = null;
            int type = -1;
            try {
                String[] now = parse(read());
                MediaTile.tick(now[2], now[3], now[4], now[1], "Playing".equals(now[5]));
                synchronized (LOCK) {
                    playing = now[0];
                    app = now[1];
                    String s = shown();
                    if (device != null && s != null && !s.equals(pushed)) {
                        name = device;
                        targets = new AppConnectTileApiListener[listenerCount];
                        System.arraycopy(LISTENERS, 0, targets, 0, listenerCount);
                    }
                    String h = method == CARPLAY ? app : null;
                    if (headerType >= 0 && listenerCount > 0 && !same(h, headerShown)) {
                        headerShown = h;
                        header = LISTENERS[0];
                        type = headerType;
                        refreshes++;
                    }
                }
                /* Outside the lock: the hooked stock methods re-enter name()/headerType(). */
                if (targets != null) for (int i = 0; i < targets.length; i++) targets[i].updateCurrentDeviceName(name);
                /* Same type again: the stock handler re-registers the header CIO, which re-reads getText(). */
                if (header != null) header._mda_setHeaderVisualization(type);
            } catch (Throwable t) {
                synchronized (LOCK) { playing = null; app = null; errors++; lastError = t.toString(); }
            }
            if (tick % 5 == 0) status();
        }
    }

    static boolean same(String a, String b) {
        return a == null ? b == null : a.equals(b);
    }

    static String read() throws IOException {
        byte[] b = new byte[16385];
        int n;
        FileInputStream in = new FileInputStream(PPS);
        try { n = in.read(b); } finally { in.close(); }
        return n > 0 && n < b.length ? new String(b, 0, n, "UTF8") : "";
    }

    /** "Title - Artist" unless stopped, else null. */
    static String text(String pps) {
        return parse(pps)[0];
    }

    /** {"Title - Artist", app, title, artist, album, status}; all null unless playing or paused. Only plain "key::value" lines. */
    static String[] parse(String pps) {
        String title = null, artist = null, album = null, status = null, appName = null;
        int at = 0;
        while (at < pps.length()) {
            int end = pps.indexOf('\n', at);
            if (end < 0) end = pps.length();
            String line = pps.substring(at, end);
            at = end + 1;
            int sep = line.indexOf("::");
            if (sep <= 0) continue;
            String key = line.substring(0, sep), value = clean(line.substring(sep + 2));
            if (key.equals("MediaItemTitle")) title = value;
            else if (key.equals("MediaItemArtist")) artist = value;
            else if (key.equals("MediaItemAlbumTitle")) album = value;
            else if (key.equals("PlaybackStatus")) status = value;
            else if (key.equals("PlaybackAppName")) appName = value;
        }
        String[] r = new String[6];
        if (status == null || status.equals("Stopped")) return r;
        r[5] = status;
        if (appName != null && appName.length() > 0) r[1] = cap(appName, MAX_APP);
        if (artist != null && artist.length() > 0) r[3] = cap(artist, MAX_TEXT);
        if (album != null && album.length() > 0) r[4] = cap(album, MAX_TEXT);
        if (title == null || title.length() == 0) return r;
        r[2] = cap(title, MAX_TEXT);
        /* StringBuffer, not "+": this J9 library has no java.lang.StringBuilder. */
        r[0] = cap(artist == null || artist.length() == 0 ? title
            : new StringBuffer(title).append(" \u2013 ").append(artist).toString(), MAX_TEXT);
        return r;
    }

    static String cap(String s, int max) {
        return s.length() > max ? s.substring(0, max) : s;
    }

    static String clean(String s) {
        StringBuffer b = new StringBuffer(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            b.append(c < ' ' || c == 0x7f ? ' ' : c);
        }
        return b.toString().trim();
    }

    static void status() {
        try {
            StringBuffer b = new StringBuffer();
            synchronized (LOCK) {
                b.append("method=").append(method).append('\n')
                 .append("header_type=").append(headerType).append('\n')
                 .append("listeners=").append(listenerCount).append('\n')
                 .append("playing=").append(playing != null).append('\n')
                 .append("app=").append(app).append('\n')
                 .append("header_wraps=").append(wraps).append('\n')
                 .append("header_reads=").append(headerReads).append('\n')
                 .append("header_refreshes=").append(refreshes).append('\n')
                 .append("errors=").append(errors).append('\n')
                 .append("last_error=").append(lastError).append('\n');
            }
            MediaTile.status(b);
            MapTile.status(b);
            FileOutputStream out = new FileOutputStream(STATUS);
            try { out.write(b.toString().getBytes("UTF8")); } finally { out.close(); }
        } catch (Throwable t) { /* diagnostics never affect the tile */ }
    }
}

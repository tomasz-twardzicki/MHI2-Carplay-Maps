/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.uitune.tile;

import java.io.File;
import java.io.FileOutputStream;
import de.vw.mib.widgets.controller.DefaultTouchAreaController;
import org.dsi.ifc.carplay.DSICarplay;

/**
 * Patch 1b starter. When the map tile is installed (its ENABLED marker) and
 * CarPlay is the App-Connect connection, it runs the installed run.sh (one
 * cptile "show 0" run) and waits for it. cptile itself refuses to start off
 * the home screen (exit 3) or while the cluster stream is idle (exit 7, checked
 * through mmap: a plain read here never saw the ring move in P1a-6), and stops
 * as soon as the HMI leaves home, so this loop only paces retries.
 * While the CarPlay map is on the tile, a tap opens CarPlay, not the OEM navigation (open()).
 * Holding the tile switches between the CarPlay and the OEM map (touch()); the choice survives a reboot.
 */
public final class MapTile implements Runnable {
    static String root = "/mnt/app/ui-tuning/02-map-tile";
    /* Next to the MU UI settings, so "Reset saved MU UI settings" also returns to the CarPlay map. Present: OEM map. */
    static File choice = new File("/mnt/icab/persistent/cpmap-ui/home-map.oem");
    static final int TILE_CLICK = 1234003311; /* out event of the big map tile's touch area (view Nm), in no other view */
    static final long HOLD_MS = 800, HOLD_MAX_MS = 10000; /* longer: the clock was set meanwhile */
    static final long SAME_TOUCH_MS = 1000;
    static final int GIVE_UP = 5; /* consecutive setup failures (exit 4-6, crash) before stopping until reboot */
    /* cptile leaves within its 1 s ring check when it will not draw: a run older than this is on screen. */
    static final long SHOWN_AFTER_MS = 1500;

    private static final Object LOCK = new Object(), SAVE = new Object();
    private static int runs, shown, notHome, idle, failures, taps, switches, lastRc = -1;
    private static long since; /* start of the running cptile, 0 when none */
    private static long down, opened;
    private static boolean gaveUp, oem, held;
    private static boolean expected; /* the last run drew, so the next one should */
    private static String lastError;

    private final boolean switching;

    private MapTile(boolean switching) { this.switching = switching; }

    static void start() {
        synchronized (LOCK) { oem = choice.exists(); }
        Thread t = new Thread(new MapTile(false), "UITuneMapTile");
        t.setDaemon(true);
        t.start();
    }

    public void run() {
        if (switching) { applySwitch(); return; }
        long wait = 2000;
        for (;;) {
            try { Thread.sleep(wait); } catch (InterruptedException stop) { return; }
            wait = 2000;
            try {
                synchronized (LOCK) {
                    if (oem || gaveUp || !installed() || !NowPlayingTile.carplay()) continue;
                    since = System.currentTimeMillis();
                }
                int rc;
                try {
                    Process p = Runtime.getRuntime().exec(new String[] {"/bin/ksh", new File(root, "run.sh").getPath()});
                    /* run.sh sends all output to /ramdisk; nothing is read from these pipes. */
                    p.getOutputStream().close();
                    p.getInputStream().close();
                    p.getErrorStream().close();
                    rc = p.waitFor();
                } finally { synchronized (LOCK) { since = 0; } }
                synchronized (LOCK) {
                    runs++;
                    lastRc = rc;
                    if (rc != 3 && !oem) expected = rc == 0;
                    if (rc == 3) notHome++;
                    else if (rc == 7) idle++;
                    else if (rc == 0) { shown++; failures = 0; }
                    else if (rc == 1) failures = 0; /* no frames: stream stopped or never started */
                    else if (++failures >= GIVE_UP) gaveUp = true;
                    if (rc != 0 && rc != 3 && rc != 7) wait = Math.min(60000, 2000L << Math.min(failures, 5));
                }
            } catch (Throwable t) {
                synchronized (LOCK) { lastError = String.valueOf(t); }
                wait = 30000;
            }
        }
    }

    /** The CarPlay map is, or is about to be, on the tile (after a return to the home screen it needs 2-4 s). Holds LOCK. */
    private static boolean carplayMap() {
        if (oem || gaveUp || !installed() || !NowPlayingTile.carplay()) return false;
        return expected || since != 0 && System.currentTimeMillis() - since >= SHOWN_AFTER_MS;
    }

    private static boolean installed() { return new File(root, "ENABLED").exists(); }

    /**
     * NavMapTileAdapter entry: the one place both the tile and its header open the OEM navigation from.
     * True: CarPlay was opened instead. One touch can arrive twice (released and clicked).
     */
    public static boolean open() {
        try {
            synchronized (LOCK) {
                long now = System.currentTimeMillis();
                if (opened != 0 && now >= opened && now - opened < SAME_TOUCH_MS) return true;
                if (!carplayMap()) return false;
            }
            DSICarplay d = MediaTile.dsi();
            if (d == null) return false;
            d.requestUI(DSICarplay.UI_NAVIGATION);
            synchronized (LOCK) { taps++; opened = System.currentTimeMillis(); }
            return true;
        } catch (Throwable t) {
            synchronized (LOCK) { lastError = String.valueOf(t); }
            return false;
        }
    }

    /**
     * DefaultTouchAreaController.fireEvent entry, for every touch area of the HMI: only the big map tile's, known by
     * its click event, is looked at. Holding it switches between the CarPlay and the OEM map. True: swallow the event.
     */
    public static boolean touch(DefaultTouchAreaController c, String event) {
        try {
            boolean press = "pressed".equals(event);
            if (!press && !"released".equals(event) && !"clicked".equals(event)) return false;
            if (c.getOutEventMapping("clicked") != TILE_CLICK) return false;
            return hold(press, System.currentTimeMillis());
        } catch (Throwable t) {
            return false;
        }
    }

    static boolean hold(boolean press, long now) {
        synchronized (LOCK) {
            if (press) { down = now; held = false; return false; }
            if (held) return true; /* the same touch's second event */
            long ms = down == 0 ? 0 : now - down;
            down = 0;
            if (ms < HOLD_MS || ms > HOLD_MAX_MS || gaveUp || !installed() || !NowPlayingTile.carplay()) return false;
            held = true;
            oem = !oem;
            expected = !oem;
            switches++;
        }
        Thread t = new Thread(new MapTile(true), "UITuneMapSwitch");
        t.setDaemon(true);
        t.start();
        return true;
    }

    /* After a switch: remember it, then end a running cptile if the OEM map was chosen. SIGTERM makes it restore the display. */
    private static void applySwitch() {
        synchronized (SAVE) {
            try {
                boolean want;
                synchronized (LOCK) { want = oem; }
                if (want) {
                    choice.getParentFile().mkdirs();
                    FileOutputStream f = new FileOutputStream(choice);
                    try { f.write("oem\n".getBytes("US-ASCII")); f.getFD().sync(); } finally { f.close(); }
                } else choice.delete();
            } catch (Throwable t) { synchronized (LOCK) { lastError = String.valueOf(t); } }
        }
        try {
            for (int i = 0; i < 10; i++) {
                synchronized (LOCK) { if (!oem || since == 0) return; }
                Runtime.getRuntime().exec(new String[] {"/bin/ksh", "-c", "read P < /ramdisk/uitune-map.pid && kill -TERM $P"}).waitFor();
                Thread.sleep(500);
            }
        } catch (Throwable t) { synchronized (LOCK) { lastError = String.valueOf(t); } }
    }

    static void status(StringBuffer b) {
        synchronized (LOCK) {
            b.append("map_taps=").append(taps).append('\n')
             .append("map_source=").append(oem ? "oem" : "carplay").append('\n')
             .append("map_switches=").append(switches).append('\n')
             .append("map_enabled=").append(installed()).append('\n')
             .append("map_runs=").append(runs).append('\n')
             .append("map_shown=").append(shown).append('\n')
             .append("map_not_home=").append(notHome).append('\n')
             .append("map_stream_idle=").append(idle).append('\n')
             .append("map_last_rc=").append(lastRc).append('\n')
             .append("map_failures=").append(failures).append('\n')
             .append("map_gave_up=").append(gaveUp).append('\n')
             .append("map_last_error=").append(lastError).append('\n');
        }
    }
}

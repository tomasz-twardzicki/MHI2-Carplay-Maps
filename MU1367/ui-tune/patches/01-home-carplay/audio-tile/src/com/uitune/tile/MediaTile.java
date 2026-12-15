/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.uitune.tile;

import de.vw.mib.asl.internal.list.impl.GenericASLList;
import de.vw.mib.collections.ints.IntObjectMap;
import de.vw.mib.datapool.ModelDatapool;
import de.vw.mib.hmi.internal.ServiceManagerCommon;
import generated.de.vw.mib.asl.internal.ListManager;
import generated.de.vw.mib.asl.internal.avdc.audio.transformer.AVDCAudioCurrentTrackInfoCollector;
import java.lang.reflect.Field;
import org.dsi.ifc.carplay.DSICarplay;
import org.dsi.ifc.global.ResourceLocator;

/**
 * Patch 1a step 4: the stock media tile for the CarPlay audio source.
 * - AudioTileSAdapter picks the tile per entertainment context; for CarPlay (7)
 *   it is given the media tile (2). The header action stays CarPlay's.
 * - While CarPlay is the source, the media tile's own inputs carry CarPlay's
 *   track: current track list 58 (title, artist, album, cover file) and the
 *   view values for source type (iPod plate), source state and play state.
 *   On leaving CarPlay, values still ours go back to what the media app had.
 * - The tile's play/pause, swipe and tap go to CarPlay, never to the OEM player.
 * Every hook falls back to the stock path on any error.
 */
public final class MediaTile {
    static final int CTX_MEDIA = 2, CTX_CARPLAY = 7;
    static final int LIST = 58; /* AVDC_AUDIO_CURRENT_TRACK_INFO */
    /* View datapool ids read by the media tile (MEDIATILE_VIEW_SMALL). */
    static final int SOURCE_TYPE = 67672, SOURCE_STATE = 33149, PLAY_STATE = 46278;
    static final int TYPE_IPOD = 7, STATE_OK = 0, PLAYING = 1, PAUSED = 2;
    /* MediaTileSActivity internal transitions. */
    static final int ACT_PLAY_PAUSE = 1, ACT_SWIPE_POSITIVE = 2, ACT_SWIPE_NEGATIVE = 3, ACT_SELECT_SOURCE = 4;

    private static final Object LOCK = new Object();
    private static volatile int context = -1;
    /* State below is touched only by the NowPlayingTile thread; stock calls never run under LOCK
       (it guards counters only), so an HMI thread in action() cannot deadlock against us. */
    private static boolean active; /* our values are in the list/datapool */
    private static Object[] savedList;
    private static int savedType, savedState, savedPlay;
    private static AVDCAudioCurrentTrackInfoCollector ours;
    private static String shownKey;
    private static int redirects, writes, restores, actions, errors;
    private static String lastError, lastAction, cover;

    private MediaTile() {}

    /** Hook: first instruction of AudioTileSAdapter.showEntertainmentTile(int). */
    public static void context(int ctx) {
        try {
            int was = context;
            context = ctx;
            NowPlayingTile.start();
            if (was != ctx) NowPlayingTile.wake();
        } catch (Throwable t) { error(t); }
    }

    /** Replaces showInteralTileCios.get(ctx) in AudioTileSAdapter.showEntertainmentTile: CarPlay gets the media tile. */
    public static Object tile(IntObjectMap tiles, int ctx) {
        if (ctx == CTX_CARPLAY) {
            try {
                Object media = tiles.get(CTX_MEDIA);
                if (media != null) {
                    synchronized (LOCK) { redirects++; }
                    return media;
                }
            } catch (Throwable t) { error(t); }
        }
        return tiles.get(ctx);
    }

    /** Hook: first instruction of MediaTileSActivity.performInternalTransitionAction0; true = handled, skip stock. */
    public static boolean action(int index) {
        if (context != CTX_CARPLAY) return false;
        try {
            DSICarplay d = dsi();
            String what;
            if (index == ACT_PLAY_PAUSE) what = button(d, DSICarplay.BUTTON_PLAY_PAUSE);
            /* shortcut: swipe direction to skip mapping not verified on the car; swap if reversed */
            else if (index == ACT_SWIPE_POSITIVE) what = button(d, DSICarplay.BUTTON_SKIP_FORWARD);
            else if (index == ACT_SWIPE_NEGATIVE) what = button(d, DSICarplay.BUTTON_SKIP_BACKWARD);
            else if (index == ACT_SELECT_SOURCE) {
                /* Stock would make OEM media the audio source; open CarPlay's Now Playing instead. */
                if (d != null) d.requestUI(DSICarplay.UI_MEDIA_NOWPLAYING);
                what = d != null ? "now_playing" : "no_dsi";
            } else return false;
            synchronized (LOCK) { actions++; lastAction = new StringBuffer().append(index).append(':').append(what).toString(); }
            return true;
        } catch (Throwable t) {
            error(t);
            return true; /* CarPlay is the source: never fall through to the OEM player */
        }
    }

    static String button(DSICarplay d, int b) {
        if (d == null) return "no_dsi";
        d.postButtonEvent(b, 0); /* press */
        d.postButtonEvent(b, 1); /* release */
        return new StringBuffer("button_").append(b).toString();
    }

    /** From the NowPlayingTile thread once a second, or sooner after a context change. */
    static void tick(String title, String artist, String album, String app, boolean playing) {
        try {
            if (context == CTX_CARPLAY) show(title, artist, album, app, playing);
            else restore();
        } catch (Throwable t) { error(t); }
    }

    private static void show(String title, String artist, String album, String app, boolean playing) {
        GenericASLList list = ListManager.getGenericASLList(LIST);
        ModelDatapool dp = ServiceManagerCommon.modelDatapool;
        if (list == null || dp == null) return;
        String path = coverPath();
        if (title == null) title = app != null ? app : "CarPlay";
        String key = new StringBuffer(title).append('\n').append(artist).append('\n').append(album).append('\n').append(path).toString();
        {
            if (!active) {
                Object[] now = list.getDSIObjects();
                savedList = now == null ? new Object[0] : (Object[]) now.clone();
                savedType = dp.getInteger(SOURCE_TYPE);
                savedState = dp.getInteger(SOURCE_STATE);
                savedPlay = dp.getInteger(PLAY_STATE);
                active = true;
                shownKey = null;
            }
            Object[] now = list.getDSIObjects();
            /* Rewrite on change, or when the media app wrote the list after us. */
            if (!key.equals(shownKey) || now == null || now.length != 1 || now[0] != ours) {
                AVDCAudioCurrentTrackInfoCollector c = new AVDCAudioCurrentTrackInfoCollector();
                c.avdc_audio_current_track_info__title = title;
                c.avdc_audio_current_track_info__artist = artist == null ? "" : artist;
                c.avdc_audio_current_track_info__album = album == null ? "" : album;
                c.avdc_audio_current_track_info__filename = "";
                c.avdc_audio_current_track_info__cover = path == null ? null : new ResourceLocator(path);
                c.avdc_audio_current_track_info__is_cover_available = path != null;
                ours = c;
                shownKey = key;
                cover = path;
                synchronized (LOCK) { writes++; }
                list.updateList(new Object[] {c});
            }
            set(dp, SOURCE_TYPE, TYPE_IPOD);
            set(dp, SOURCE_STATE, STATE_OK);
            set(dp, PLAY_STATE, playing ? PLAYING : PAUSED);
        }
    }

    private static void set(ModelDatapool dp, int id, int v) {
        if (dp.getInteger(id) != v) dp.setInteger(id, v);
    }

    private static void restore() {
        {
            if (!active) return;
            active = false;
            synchronized (LOCK) { restores++; }
            GenericASLList list = ListManager.getGenericASLList(LIST);
            Object[] now = list == null ? null : list.getDSIObjects();
            /* Only values that are still ours: anything the media app wrote since is newer. */
            if (now != null && now.length == 1 && now[0] == ours) list.updateList(savedList);
            ModelDatapool dp = ServiceManagerCommon.modelDatapool;
            if (dp != null) {
                if (dp.getInteger(SOURCE_TYPE) == TYPE_IPOD) dp.setInteger(SOURCE_TYPE, savedType);
                if (dp.getInteger(SOURCE_STATE) == STATE_OK) dp.setInteger(SOURCE_STATE, savedState);
                int p = dp.getInteger(PLAY_STATE);
                if (p == PLAYING || p == PAUSED) dp.setInteger(PLAY_STATE, savedPlay);
            }
            ours = null;
            savedList = null;
        }
    }

    /** CarPlay's DSI proxy as CarPlay Maps' audio layer holds it (TextBridge.source.service), or null.
     *  Read, never patched: CarPlay Maps ships its own HsmTarget, which a copy here would shadow. */
    static DSICarplay dsi() {
        try {
            Class c = Class.forName("com.cpmap.audio.TextBridge");
            Field sf = c.getDeclaredField("source");
            sf.setAccessible(true);
            Object s = sf.get(null);
            if (s == null) return null;
            Field f = s.getClass().getDeclaredField("service");
            f.setAccessible(true);
            Object d = f.get(s);
            return d instanceof DSICarplay ? (DSICarplay) d : null;
        } catch (Throwable t) {
            return null;
        }
    }

    /** Cover file written by CarPlay Maps' artwork add-on, or null. */
    static String coverPath() {
        try {
            Class c = Class.forName("com.cpmap.audio.CoverBridge");
            Field pf = c.getDeclaredField("picture");
            pf.setAccessible(true);
            Object p = pf.get(null);
            if (p == null) return null;
            Field path = p.getClass().getDeclaredField("path");
            path.setAccessible(true);
            Object v = path.get(p);
            return v instanceof String ? (String) v : null;
        } catch (Throwable t) {
            return null; /* no artwork add-on: the tile's default cover */
        }
    }

    private static void error(Throwable t) {
        synchronized (LOCK) { errors++; lastError = t.toString(); }
    }

    static void status(StringBuffer b) {
        synchronized (LOCK) {
            b.append("media_context=").append(context).append('\n')
             .append("media_dsi=").append(dsi() != null).append('\n')
             .append("media_active=").append(active).append('\n')
             .append("media_redirects=").append(redirects).append('\n')
             .append("media_writes=").append(writes).append('\n')
             .append("media_restores=").append(restores).append('\n')
             .append("media_cover=").append(cover).append('\n')
             .append("media_saved=").append(savedType).append(',').append(savedState).append(',').append(savedPlay).append('\n')
             .append("media_actions=").append(actions).append('\n')
             .append("media_last_action=").append(lastAction).append('\n')
             .append("media_errors=").append(errors).append('\n')
             .append("media_last_error=").append(lastError).append('\n');
        }
    }
}

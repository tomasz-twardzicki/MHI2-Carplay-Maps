/* SPDX-License-Identifier: GPL-3.0-or-later. Host test: java -Xverify:all, patched classes before stock.jar. */
package com.uitune.tile;

public final class NowPlayingTileTest {
    static void eq(Object want, Object got) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want <" + want + "> got <" + got + ">");
    }
    static void set(String field, Object v) throws Exception {
        java.lang.reflect.Field f = MapTile.class.getDeclaredField(field);
        f.setAccessible(true);
        f.set(null, v);
    }
    static void open(boolean want) throws Exception { set("opened", Long.valueOf(0)); eq(Boolean.valueOf(want), Boolean.valueOf(MapTile.open())); }
    static void hold(boolean want, long ms) {
        eq(Boolean.FALSE, Boolean.valueOf(MapTile.hold(true, 1000)));
        eq(Boolean.valueOf(want), Boolean.valueOf(MapTile.hold(false, 1000 + ms))); /* released */
        eq(Boolean.valueOf(want), Boolean.valueOf(MapTile.hold(false, 1001 + ms))); /* clicked */
    }
    static void chosen(boolean oem) throws Exception {
        for (int i = 0; i < 100 && MapTile.choice.exists() != oem; i++) Thread.sleep(20);
        eq(Boolean.valueOf(oem), Boolean.valueOf(MapTile.choice.exists()));
    }
    /* Big map tile: tap and header open CarPlay only while its map is (about to be) there; a hold switches the map. */
    static void mapTile(ClassLoader cl) throws Exception {
        Class.forName("de.vw.mib.appadapter.navmaptile.NavMapTileAdapter", false, cl).getDeclaredMethods();
        final int[] ui = new int[2];
        com.cpmap.audio.TextBridge.source = new com.cpmap.audio.TextBridge.Source((org.dsi.ifc.carplay.DSICarplay) java.lang.reflect.Proxy.newProxyInstance(cl,
            new Class[] {org.dsi.ifc.carplay.DSICarplay.class}, new java.lang.reflect.InvocationHandler() {
                public Object invoke(Object p, java.lang.reflect.Method m, Object[] v) {
                    if (m.getName().equals("requestUI")) { ui[0]++; ui[1] = ((Integer) v[0]).intValue(); }
                    return null;
                } }));
        java.io.File dir = java.io.File.createTempFile("maptile", "");
        dir.delete(); dir.mkdirs();
        MapTile.root = dir.getPath();
        MapTile.choice = new java.io.File(new java.io.File(dir, "prefs"), "home-map.oem");
        java.io.File enabled = new java.io.File(dir, "ENABLED");
        enabled.createNewFile();
        Long old = Long.valueOf(System.currentTimeMillis() - 2 * MapTile.SHOWN_AFTER_MS);

        open(false); hold(false, 900); /* CarPlay not connected: stock, also for a hold */
        NowPlayingTile.method = NowPlayingTile.CARPLAY;
        open(false); /* no map seen yet */
        set("since", Long.valueOf(System.currentTimeMillis())); open(false); /* still in its start checks */
        set("since", old); open(true); /* drawing */
        set("since", Long.valueOf(0)); set("expected", Boolean.TRUE); open(true); /* back on the home screen, map about to show */
        eq(Integer.valueOf(2), Integer.valueOf(ui[0])); eq(Integer.valueOf(org.dsi.ifc.carplay.DSICarplay.UI_NAVIGATION), Integer.valueOf(ui[1]));
        eq(Boolean.TRUE, Boolean.valueOf(MapTile.open())); eq(Integer.valueOf(2), Integer.valueOf(ui[0])); /* second event of one touch */

        hold(false, 300); hold(false, 60000); chosen(false); /* a tap; a clock jump */
        hold(true, 900); chosen(true); open(false); /* OEM map chosen: the tap opens the OEM navigation */
        hold(true, 900); chosen(false); open(true);
        enabled.delete(); open(false); hold(false, 900);
        enabled.createNewFile();

        /* The patched touch area: a hold of the tile's own area is swallowed, other areas are left alone. */
        String touch = "de.vw.mib.widgets.controller.DefaultTouchAreaController";
        String[] inner = {"", "$1", "$EventAccumulator", "$DragEventAccumulator"};
        for (int i = 0; i < inner.length; i++) Class.forName(touch + inner[i], true, cl).getDeclaredConstructors();
        /* Its constructor needs the unit's services. */
        java.lang.reflect.Field u = sun.misc.Unsafe.class.getDeclaredField("theUnsafe");
        u.setAccessible(true);
        de.vw.mib.widgets.controller.DefaultTouchAreaController c =
            (de.vw.mib.widgets.controller.DefaultTouchAreaController) ((sun.misc.Unsafe) u.get(null)).allocateInstance(Class.forName(touch));
        c.setOutEventMapping("clicked", 5);
        set("down", old); eq(Boolean.FALSE, Boolean.valueOf(MapTile.touch(c, "released")));
        c.setOutEventMapping("clicked", MapTile.TILE_CLICK);
        eq(Boolean.FALSE, Boolean.valueOf(MapTile.touch(c, "dragged")));
        java.lang.reflect.Method fire = c.getClass().getDeclaredMethod("fireEvent", new Class[] {String.class, int.class, int.class, int.class, int.class});
        fire.setAccessible(true);
        set("held", Boolean.FALSE); set("down", old);
        Object[] v = {"released", Integer.valueOf(1), Integer.valueOf(1), Integer.valueOf(0), Integer.valueOf(0)};
        fire.invoke(c, v); chosen(true); /* returns before the stock code, which needs a widget */
        set("held", Boolean.FALSE);
        try { fire.invoke(c, v); throw new AssertionError("stock code not reached"); }
        catch (java.lang.reflect.InvocationTargetException stock) { eq(NullPointerException.class, stock.getCause().getClass()); }
        StringBuffer b = new StringBuffer(); MapTile.status(b);
        if (b.toString().indexOf("map_source=oem\nmap_switches=3\n") < 0 || b.toString().indexOf("map_taps=3\n") < 0) throw new AssertionError(b);

        set("oem", Boolean.FALSE); set("expected", Boolean.FALSE); set("down", Long.valueOf(0));
        MapTile.choice.delete(); enabled.delete();
        NowPlayingTile.method = 1;
        com.cpmap.audio.TextBridge.source = null;
    }
    public static void main(String[] a) throws Exception {
        String base = "[n]@nowplaying\nMediaItemArtist::Artist\nMediaItemTitle::Song\n";
        eq("Song – Artist", NowPlayingTile.text(base + "PlaybackStatus::Playing\n"));
        eq("Song – Artist", NowPlayingTile.text(base + "PlaybackStatus::Paused\n"));
        eq(null, NowPlayingTile.text(base + "PlaybackStatus::Stopped\n"));
        eq(null, NowPlayingTile.text(base));
        eq(null, NowPlayingTile.text("MediaItemTitle::\nPlaybackStatus::Playing\n"));
        eq("Song", NowPlayingTile.text("MediaItemTitle::Song\nMediaItemArtist::\nPlaybackStatus::Playing"));
        eq(null, NowPlayingTile.text("MediaItemTitle:b64:U29uZw==\nPlaybackStatus::Playing\n")); /* encoded values are skipped */
        eq("A B", NowPlayingTile.clean(" A\tB\u0001 "));
        StringBuffer longTitle = new StringBuffer();
        for (int i = 0; i < 200; i++) longTitle.append('x');
        eq(Integer.valueOf(NowPlayingTile.MAX_TEXT), Integer.valueOf(NowPlayingTile.text("MediaItemTitle::" + longTitle + "\nPlaybackStatus::Playing").length()));
        String[] r = NowPlayingTile.parse(base + "PlaybackAppName::Spotify\nPlaybackStatus::Paused\n");
        eq("Song – Artist", r[0]);
        eq("Spotify", r[1]);
        eq(null, NowPlayingTile.parse(base + "PlaybackAppName::Spotify\nPlaybackStatus::Stopped\n")[1]);
        eq("Music", NowPlayingTile.parse("PlaybackAppName::Music\nPlaybackStatus::Playing\n")[1]); /* app known before the title */
        r = NowPlayingTile.parse(base + "MediaItemAlbumTitle::LP\nPlaybackStatus::Playing\n");
        eq("Song", r[2]); eq("Artist", r[3]); eq("LP", r[4]); eq("Playing", r[5]);
        r = NowPlayingTile.parse("MediaItemTitle::Song\nPlaybackStatus::Paused\n");
        eq(null, r[3]); eq(null, r[4]); eq("Paused", r[5]);

        de.vw.mib.cio.framework.CioIntentVisualization stock =
            new de.vw.mib.cio.CioIntentVisualizationImpl(null, null, null, null, "App-Connect", null, null);
        eq(stock, NowPlayingTile.header(stock, 0)); /* other headers untouched */
        eq(null, NowPlayingTile.header(null, 1));
        de.vw.mib.cio.framework.CioIntentVisualization h = NowPlayingTile.header(stock, 1);
        eq("App-Connect", h.getText()); /* not CarPlay yet */
        NowPlayingTile.method = NowPlayingTile.CARPLAY;
        eq("App-Connect", h.getText()); /* CarPlay, app unknown */
        NowPlayingTile.app = "Apple Music";
        eq("Apple Music", h.getText());
        eq("Apple Music", NowPlayingTile.header(stock, 3).getText());
        NowPlayingTile.method = 1;
        eq("App-Connect", h.getText());

        ClassLoader cl = NowPlayingTileTest.class.getClassLoader();
        Class.forName("generated.de.vw.mib.appconnecttilesmedia.appui.internal.AppConnectTileSmediaCioVisualizationService", true, cl);
        /* Verified, not initialized: their static initializers need the unit's services. */
        Class.forName("de.vw.mib.appadapter.audiotiles.AudioTileSAdapter", false, cl).getDeclaredMethods();
        Class.forName("generated.de.vw.mib.mediatiles.sm.MediaTileSActivity", false, cl).getDeclaredMethods();
        eq(null, MediaTile.dsi()); /* no CarPlay Maps audio layer on the host */

        /* Media tile: CarPlay (7) gets the media tile (2), others and a missing media tile stay stock. */
        de.vw.mib.collections.ints.IntObjectMap tiles = new de.vw.mib.collections.ints.IntObjectOptHashMap();
        tiles.put(7, "appconnect");
        eq("appconnect", MediaTile.tile(tiles, 7)); /* media tile not registered */
        tiles.put(2, "media");
        tiles.put(1, "tuner");
        eq("media", MediaTile.tile(tiles, 7));
        eq("tuner", MediaTile.tile(tiles, 1));
        eq("media", MediaTile.tile(tiles, 2));
        /* Actions go to the stock path unless CarPlay is the source; with CarPlay they never reach the OEM player. */
        eq(Boolean.FALSE, Boolean.valueOf(MediaTile.action(MediaTile.ACT_PLAY_PAUSE)));
        MediaTile.context(7);
        eq(Boolean.TRUE, Boolean.valueOf(MediaTile.action(MediaTile.ACT_PLAY_PAUSE)));
        eq(Boolean.TRUE, Boolean.valueOf(MediaTile.action(MediaTile.ACT_SELECT_SOURCE)));
        eq(Boolean.FALSE, Boolean.valueOf(MediaTile.action(9)));
        MediaTile.context(2);
        eq(Boolean.FALSE, Boolean.valueOf(MediaTile.action(MediaTile.ACT_SELECT_SOURCE)));
        eq(null, MediaTile.coverPath()); /* no CarPlay Maps artwork add-on on the host */
        mapTile(cl);
        { StringBuffer b = new StringBuffer(); MapTile.status(b);
          eq(Boolean.TRUE, Boolean.valueOf(b.toString().indexOf("map_stream_idle=0\n") >= 0 && b.toString().indexOf("map_last_error=null\n") >= 0)); }
        StringBuffer st = new StringBuffer();
        MediaTile.status(st);
        MapTile.status(st);
        if (st.toString().indexOf("map_enabled=false") < 0 || st.toString().indexOf("media_actions=2") < 0) throw new AssertionError(st);
        /* Initializing forces bytecode verification of the patched factory class against the stock library. */
        Class.forName("de.vw.mib.appadapter.appconnecttiles.component.AppConnectTileApiListener", true, NowPlayingTileTest.class.getClassLoader())
            .getMethod("updateCurrentDeviceName", String.class);
        System.out.println("AUDIO_TILE_HOST_TEST_OK");
    }
}

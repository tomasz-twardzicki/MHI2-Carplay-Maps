/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.cpmap.rgi;

import java.io.File;
import java.io.FileOutputStream;
import org.dsi.ifc.navigation.PosPosition;

/**
 * Hands VW's own position to wlcpd, which sends it to the phone (wlcpd/wlcp_loc.h). Called for every position update of the
 * factory navigation, on its thread, from GpsProbe.position. Does nothing but one File.exists() unless wlcpd asked for it
 * (WANT, made when the phone starts location updates and removed when it stops them).
 *
 * The time is taken first, so it is the time the position arrived. Written in place: "seq" at the start and "end" at the end tell
 * wlcpd whether the file is complete. The directory is left out of every log export. Raw factory units; hdop is in tenths.
 */
public final class CarPosition {
    static final String PATH = "/ramdisk/wcp-rg/car-position";
    static final String WANT = "/ramdisk/wcp-rg/car-position.want";
    static final int GIVE_UP = 20; // write errors in a row
    static int seq;
    static int failures;

    private CarPosition() {
    }

    static String text(PosPosition p, int valid, long now, int number) {
        double h = p.hdop;
        return new StringBuffer(200).append("v=1\nseq=").append(number).append("\nt=").append(now).append("\nvalid=").append(valid)
                .append("\nstate=").append(p.state).append("\nlat=").append(p.latitude).append("\nlon=").append(p.longitude)
                .append("\ndir=").append(p.directionAngle).append("\nspeed=").append(p.speed).append("\nrel=").append(p.reliability)
                .append("\nsats=").append((int) p.usedSatellites).append("\nhdop10=").append(h > 0.0 && h < 1000.0 ? (int) (h + 0.5) : 0)
                .append("\nend=").append(number).append("\n").toString();
    }

    public static synchronized void update(PosPosition p, int valid, int instance) {
        if (failures >= GIVE_UP || p == null || instance != 0) {
            return;
        }
        FileOutputStream out = null;
        try {
            if (!new File(WANT).exists()) {
                return;
            }
            long now = LiveBridge.now();
            seq = seq == 0x7FFFFFFF ? 1 : seq + 1;
            byte[] b = text(p, valid, now, seq).getBytes("ISO-8859-1");
            out = new FileOutputStream(PATH);
            out.write(b);
            out.close();
            out = null;
            failures = 0;
        } catch (Throwable t) { // never disturb the factory dispatcher
            failures++;
        }
        if (out != null) {
            try {
                out.close();
            } catch (Throwable t) {
                failures++;
            }
        }
    }
}

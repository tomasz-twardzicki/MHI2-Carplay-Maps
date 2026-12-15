/* SPDX-License-Identifier: GPL-3.0-or-later. Host test stand-in for CarPlay Maps' TextBridge. */
package com.cpmap.audio;

public final class TextBridge {
    public static Source source;
    public static final class Source {
        final org.dsi.ifc.carplay.DSICarplay service;
        public Source(org.dsi.ifc.carplay.DSICarplay s) { service = s; }
    }
}

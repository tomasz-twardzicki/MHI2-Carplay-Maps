/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.uitune.tile;

import de.vw.mib.cio.framework.CioIntentVisualization;
import de.vw.mib.graphics.Color;
import de.vw.mib.graphics.image.Image;

/** The stock App-Connect/CarPlay tile header, with the playing CarPlay app as its text. */
final class HeaderVisualization implements CioIntentVisualization {
    private final CioIntentVisualization stock;

    HeaderVisualization(CioIntentVisualization stock) { this.stock = stock; }

    public String getText() {
        try {
            String app = NowPlayingTile.headerText();
            if (app != null) return app;
        } catch (Throwable t) { /* stock text */ }
        return stock.getText();
    }

    public Color[] getContextColors() { return stock.getContextColors(); }
    public Color[] getIconColors() { return stock.getIconColors(); }
    public Color[] getIconGlowColors() { return stock.getIconGlowColors(); }
    public Image[] getIcons() { return stock.getIcons(); }
    public Color[] getTextColors() { return stock.getTextColors(); }
    public Color[] getTextGlowColors() { return stock.getTextGlowColors(); }
}

/* Host-only: exercise the exact stores consumed by the v1.5.4 runtime. GPL-3.0+ */
import java.io.File;
import org.omonob.cpmap.ui.*;
public final class TestPreferences {
    public static void main(String[] args)throws Exception {
        File root=new File(args[0]);
        ProjectionSettings.State p=new ProjectionSettings(root).read();
        DisplaySettings.State d=new DisplaySettings(root).read();
        AnimationSettings.State a=new AnimationSettings(root,null).read();
        if(!ProjectionSettings.validPair(p.mapMask,p.mirrorMask))throw new AssertionError("projection pair");
        if(p.source.equals("default")&&new File(root,"settings.state").exists())throw new AssertionError("projection rejected");
        if(d.source.equals("default")&&new File(root,"display.state").exists())throw new AssertionError("display rejected");
        if(a.source.equals("default")&&new File(root,"animation.state").exists())throw new AssertionError("animation rejected");
        System.out.println("PREFERENCES_READ_PASS map="+p.mapMask+" mirror="+p.mirrorMask+" information="+p.information+" stream="+d.stream+" layout="+d.layout+" animation="+a.mode);
    }
}

/* SPDX-License-Identifier: GPL-3.0-or-later. Host-only ASM tool.
 * Usage: PatchApiListener <stock AppConnectTileApiListener.class> <stock AppConnectTileSmediaCioVisualizationService.class>
 *        <stock AudioTileSAdapter.class> <stock MediaTileSActivity.class> <stock NavMapTileAdapter.class>
 *        <stock DefaultTouchAreaController.class>
 *        <helper classes dir> <output dir>
 * Adds three entry hooks to the listener and a return hook to the header
 * visualization service (step 2, written at class version 46 as before);
 * redirects the CarPlay audio tile to the media tile and routes the media
 * tile's actions to CarPlay (step 4); lets the big map tile open CarPlay and be held to switch its map. Helper classes are written at version 46. */
import java.nio.file.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class PatchApiListener implements Opcodes {
    static final String TARGET = "de/vw/mib/appadapter/appconnecttiles/component/AppConnectTileApiListener";
    static final String HELPER = "com/uitune/tile/NowPlayingTile";
    static final String SERVICE = "generated/de/vw/mib/appconnecttilesmedia/appui/internal/AppConnectTileSmediaCioVisualizationService";
    static final String VIS = "Lde/vw/mib/cio/framework/CioIntentVisualization;";
    static final String MEDIA = "com/uitune/tile/MediaTile";
    static final String TILES = "de/vw/mib/appadapter/audiotiles/AudioTileSAdapter";
    static final String INTMAP = "de/vw/mib/collections/ints/IntObjectMap";
    static final String ACTIVITY = "generated/de/vw/mib/mediatiles/sm/MediaTileSActivity";
    static final String CALLBACK = "generated/de/vw/mib/appadapter/appconnecttiles/AppConnectModelApiCallback";
    static final String NAV = "de/vw/mib/appadapter/navmaptile/NavMapTileAdapter";
    static final String TOUCH = "de/vw/mib/widgets/controller/DefaultTouchAreaController";
    static final String CIO = "de/vw/mib/cio/ContentInformationObject";
    static final String MAP = "com/uitune/tile/MapTile";

    static void require(boolean ok, String what) { if (!ok) throw new IllegalStateException("Factory shape differs: " + what); }

    static MethodNode method(ClassNode c, String name, String desc) {
        MethodNode found = null;
        for (MethodNode m : c.methods) if (m.name.equals(name)) { require(found == null, "overload " + name); found = m; }
        require(found != null && found.desc.equals(desc), name + desc);
        return found;
    }

    static int calls(MethodNode m, String owner, String name) {
        int n = 0;
        for (AbstractInsnNode i : m.instructions.toArray())
            if (i instanceof MethodInsnNode && ((MethodInsnNode) i).owner.equals(owner) && ((MethodInsnNode) i).name.equals(name)) n++;
        return n;
    }

    static ClassNode read(String file, String name, int version) throws Exception {
        ClassNode c = new ClassNode();
        new ClassReader(Files.readAllBytes(Paths.get(file))).accept(c, ClassReader.SKIP_FRAMES);
        require(c.name.equals(name) && c.version == version, "class " + name);
        return c;
    }

    static void write(ClassNode c, Path out) throws Exception {
        write(c, out, V1_2);
    }

    /* Everything is written at 46: the J9 on the unit rejects 49 (P1a-5 blank audio tile). */
    static void write(ClassNode c, Path out, int version) throws Exception {
        c.version = version;
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        c.accept(w);
        Path dest = out.resolve(c.name + ".class");
        Files.createDirectories(dest.getParent());
        Files.write(dest, w.toByteArray());
    }

    /* Appends: if (call) return; */
    static void unless(InsnList h, MethodInsnNode call) {
        LabelNode stock = new LabelNode();
        h.add(call);
        h.add(new JumpInsnNode(IFEQ, stock));
        h.add(new InsnNode(RETURN));
        h.add(stock);
    }

    /* Entry hook on a statemachine activity's performInternalTransitionAction0: helper(index) true = handled, skip stock. */
    static void actionHook(String file, String name, String helper, String call, Path out) throws Exception {
        ClassNode ma = read(file, name, 46);
        MethodNode act = method(ma, "performInternalTransitionAction0", "(I)V");
        AbstractInsnNode first = act.instructions.getFirst();
        while (first instanceof LabelNode || first instanceof LineNumberNode) first = first.getNext();
        require(first.getOpcode() == ILOAD && first.getNext().getOpcode() == ALOAD && first.getNext().getNext() instanceof FieldInsnNode
            && first.getNext().getNext().getNext().getOpcode() == ISUB, "action index prologue " + name);
        FieldInsnNode it = (FieldInsnNode) first.getNext().getNext();
        /* IT_OFFSET is inherited from the activity base class; the prologue proves the stock code reads it this way. */
        require(it.name.equals("IT_OFFSET") && it.desc.equals("I") && it.getOpcode() == GETFIELD, "action index field " + name);
        LabelNode stockAction = new LabelNode();
        InsnList h = new InsnList();
        h.add(new VarInsnNode(ILOAD, 1));
        h.add(new VarInsnNode(ALOAD, 0));
        h.add(new FieldInsnNode(GETFIELD, it.owner, it.name, it.desc));
        h.add(new InsnNode(ISUB));
        h.add(new MethodInsnNode(INVOKESTATIC, helper, call, "(I)Z", false));
        h.add(new JumpInsnNode(IFEQ, stockAction));
        h.add(new InsnNode(RETURN));
        h.add(stockAction);
        act.instructions.insert(h);
        write(ma, out, 46);
    }

    public static void main(String[] args) throws Exception {
        Path out = Paths.get(args[7]);
        ClassNode c = new ClassNode();
        new ClassReader(Files.readAllBytes(Paths.get(args[0]))).accept(c, ClassReader.SKIP_FRAMES);
        require(c.name.equals(TARGET) && c.version == V1_5, "class");

        MethodNode name = method(c, "updateCurrentDeviceName", "(Ljava/lang/String;)V");
        require(calls(name, CALLBACK, "_update_getCurrentActiveDeviceName") == 1, "device name update");
        InsnList h = new InsnList();
        h.add(new VarInsnNode(ALOAD, 0));
        h.add(new VarInsnNode(ALOAD, 1));
        h.add(new MethodInsnNode(INVOKESTATIC, HELPER, "name", "(L" + TARGET + ";Ljava/lang/String;)Ljava/lang/String;", false));
        h.add(new VarInsnNode(ASTORE, 1));
        name.instructions.insert(h);

        MethodNode method = method(c, "updateCurrentConnectionMethod", "(I)V");
        require(calls(method, CALLBACK, "_update_getCurrentActiveConnectionMethod") == 1, "connection method update");
        h = new InsnList();
        h.add(new VarInsnNode(ALOAD, 0));
        h.add(new VarInsnNode(ILOAD, 1));
        h.add(new MethodInsnNode(INVOKESTATIC, HELPER, "method", "(L" + TARGET + ";I)V", false));
        method.instructions.insert(h);

        MethodNode header = method(c, "_mda_setHeaderVisualization", "(I)V");
        require(calls(header, "de/vw/mib/appadapter/appconnecttiles/component/AppConnectTileComponentHandler", "updateHeadervisualization") == 1,
            "header visualization update");
        h = new InsnList();
        h.add(new VarInsnNode(ALOAD, 0));
        h.add(new VarInsnNode(ILOAD, 1));
        h.add(new MethodInsnNode(INVOKESTATIC, HELPER, "headerType", "(L" + TARGET + ";I)V", false));
        header.instructions.insert(h);
        write(c, out);

        ClassNode s = new ClassNode();
        new ClassReader(Files.readAllBytes(Paths.get(args[1]))).accept(s, ClassReader.SKIP_FRAMES);
        require(s.name.equals(SERVICE) && s.version == 46, "service class");
        MethodNode vis = method(s, "getVisualizationByIndex", "(I)" + VIS);
        int returns = 0;
        for (AbstractInsnNode i : vis.instructions.toArray()) {
            require(!(i instanceof VarInsnNode && ((VarInsnNode) i).var == 1 && i.getOpcode() == ISTORE), "index overwritten");
            if (i.getOpcode() != ARETURN) continue;
            returns++;
            h = new InsnList();
            h.add(new VarInsnNode(ILOAD, 1));
            h.add(new MethodInsnNode(INVOKESTATIC, HELPER, "header", "(" + VIS + "I)" + VIS, false));
            vis.instructions.insertBefore(i, h);
        }
        require(returns == 8, "visualization returns " + returns);
        write(s, out);

        /* Audio tile host: CarPlay (context 7) gets the media tile; the header action lookup stays per context. */
        ClassNode at = read(args[2], TILES, 49);
        MethodNode show = method(at, "showEntertainmentTile", "(I)V");
        java.util.List<MethodInsnNode> gets = new java.util.ArrayList<>();
        for (AbstractInsnNode i : show.instructions.toArray()) {
            require(!(i instanceof VarInsnNode && i.getOpcode() == ISTORE && ((VarInsnNode) i).var == 1), "context overwritten");
            if (i instanceof MethodInsnNode && ((MethodInsnNode) i).owner.equals(INTMAP) && ((MethodInsnNode) i).name.equals("get")) gets.add((MethodInsnNode) i);
        }
        require(gets.size() == 2, "tile map lookups " + gets.size());
        AbstractInsnNode field = gets.get(0).getPrevious().getPrevious();
        require(field instanceof FieldInsnNode && ((FieldInsnNode) field).name.equals("showInteralTileCios")
            && gets.get(0).getPrevious().getOpcode() == ILOAD, "tile view lookup");
        show.instructions.set(gets.get(0), new MethodInsnNode(INVOKESTATIC, MEDIA, "tile", "(L" + INTMAP + ";I)Ljava/lang/Object;", false));
        h = new InsnList();
        h.add(new VarInsnNode(ILOAD, 1));
        h.add(new MethodInsnNode(INVOKESTATIC, MEDIA, "context", "(I)V", false));
        show.instructions.insert(h);
        write(at, out, V1_2);

        /* Media tile actions: while CarPlay is the source they go to CarPlay instead of the OEM player. */
        actionHook(args[3], ACTIVITY, MEDIA, "action", out);
        /* Big map tile: its body (model API) and its header button (CIO action 1) both open the OEM navigation here. */
        ClassNode nav = read(args[4], NAV, 46);
        MethodNode enter = method(nav, "_mda_navMapTileEnterNavContext", "()V");
        MethodNode exec = method(nav, "execute", "(L" + CIO + ";Lde/vw/mib/cio/CioActionParameters;)V");
        require(calls(enter, "de/vw/mib/cio/CioDispatcher", "dispatch") == 1 && calls(exec, "de/vw/mib/cio/CioDispatcher", "dispatch") == 1
            && calls(exec, CIO, "getActionId") == 1, "nav tile dispatch");
        h = new InsnList();
        unless(h, new MethodInsnNode(INVOKESTATIC, MAP, "open", "()Z", false));
        enter.instructions.insert(h);
        h = new InsnList();
        LabelNode notHeader = new LabelNode();
        h.add(new VarInsnNode(ALOAD, 1));
        h.add(new MethodInsnNode(INVOKEINTERFACE, CIO, "getActionId", "()I", true));
        h.add(new InsnNode(ICONST_1));
        h.add(new JumpInsnNode(IF_ICMPNE, notHeader));
        unless(h, new MethodInsnNode(INVOKESTATIC, MAP, "open", "()Z", false));
        h.add(notHeader);
        exec.instructions.insert(h);
        write(nav, out, 46);

        /* Touch areas: the helper acts on the big map tile's only, every other one runs the stock code. */
        ClassNode touch = read(args[5], TOUCH, 46);
        MethodNode fire = method(touch, "fireEvent", "(Ljava/lang/String;IIII)V");
        require(calls(fire, TOUCH, "firePointEvent") == 1, "touch event");
        h = new InsnList();
        h.add(new VarInsnNode(ALOAD, 0));
        h.add(new VarInsnNode(ALOAD, 1));
        unless(h, new MethodInsnNode(INVOKESTATIC, MAP, "touch", "(L" + TOUCH + ";Ljava/lang/String;)Z", false));
        fire.instructions.insert(h);
        write(touch, out, 46);

        try (java.util.stream.Stream<Path> paths = Files.walk(Paths.get(args[6]))) {
            for (Path p : (Iterable<Path>) paths.filter(x -> x.toString().endsWith(".class"))::iterator) {
                ClassNode helper = new ClassNode();
                new ClassReader(Files.readAllBytes(p)).accept(helper, ClassReader.SKIP_FRAMES);
                require(helper.name.startsWith("com/uitune/"), "helper package " + helper.name);
                write(helper, out);
            }
        }
    }
}

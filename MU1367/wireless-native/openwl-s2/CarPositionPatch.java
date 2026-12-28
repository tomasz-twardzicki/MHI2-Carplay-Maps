/* SPDX-License-Identifier: GPL-3.0-or-later */
import java.nio.file.*;
import java.util.*;
import org.objectweb.asm.*;
/** old class files for the unit's J9 (version 46, no frames), and the one call in GpsProbe.position */
public final class CarPositionPatch implements Opcodes {
    static byte[] old(byte[] raw) {
        ClassWriter w = new ClassWriter(0);
        new ClassReader(raw).accept(new ClassVisitor(ASM9, w) {
            public void visit(int v, int a, String n, String s, String sup, String[] i) { super.visit(V1_2, a, n, null, sup, i); }
        }, ClassReader.SKIP_FRAMES);
        return w.toByteArray();
    }
    static byte[] hook(byte[] raw) {
        ClassWriter w = new ClassWriter(0);
        final int[] hits = new int[1];
        new ClassReader(raw).accept(new ClassVisitor(ASM9, w) {
            public MethodVisitor visitMethod(int a, String n, String d, String s, String[] e) {
                MethodVisitor m = super.visitMethod(a, n, d, s, e);
                if (!n.equals("position") || !d.equals("(Lorg/dsi/ifc/navigation/PosPosition;II)V")) return m;
                if ((a & ACC_STATIC) == 0) throw new IllegalStateException();
                hits[0]++;
                return new MethodVisitor(ASM9, m) {
                    public void visitCode() {
                        super.visitCode();
                        visitVarInsn(ALOAD, 0); visitVarInsn(ILOAD, 1); visitVarInsn(ILOAD, 2);
                        visitMethodInsn(INVOKESTATIC, "com/cpmap/rgi/CarPosition", "update", d, false);
                    }
                    public void visitMaxs(int st, int lo) { super.visitMaxs(Math.max(st, 3), lo); }
                };
            }
        }, 0);
        if (hits[0] != 1) throw new IllegalStateException("position() not found once");
        return w.toByteArray();
    }
    public static void main(String[] a) throws Exception {
        byte[] raw = Files.readAllBytes(Paths.get(a[1]));
        Files.write(Paths.get(a[2]), a[0].equals("old") ? old(raw) : hook(raw));
    }
}

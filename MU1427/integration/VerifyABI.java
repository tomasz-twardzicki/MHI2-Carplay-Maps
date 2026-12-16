/* Host-only firmware linkage verification. SPDX-License-Identifier: GPL-3.0-or-later */
import java.io.*;
import java.util.*;
import java.util.jar.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

public final class VerifyABI {
    static final Map<String,ClassNode> classes=new HashMap<String,ClassNode>();
    static final Map<String,ClassNode> installed=new HashMap<String,ClassNode>();
    static final Set<String> missing=new TreeSet<String>();
    static int references;
    static ClassNode read(byte[] b) {
        ClassNode c=new ClassNode();new ClassReader(b).accept(c,ClassReader.SKIP_FRAMES);return c;
    }
    static void load(String path,boolean patch)throws Exception {
        JarFile jar=new JarFile(path);
        for(Enumeration<JarEntry> e=jar.entries();e.hasMoreElements();) {
            JarEntry entry=e.nextElement();if(!entry.getName().endsWith(".class"))continue;
            ByteArrayOutputStream out=new ByteArrayOutputStream();InputStream in=jar.getInputStream(entry);
            byte[] buf=new byte[8192];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);in.close();
            byte[] bytes=out.toByteArray();ClassNode c=read(bytes);
            if(patch) {
                if(c.version!=Opcodes.V1_2 || bytes.length>65536)throw new AssertionError("class format/size: "+c.name);
                if(installed.put(c.name,c)!=null)throw new AssertionError("duplicate installed class: "+c.name);
            }
            classes.put(c.name,c);
        }
        jar.close();
    }
    static boolean member(String owner,String name,String desc,boolean field,Set<String> seen) {
        if(owner.startsWith("["))return name.equals("clone") || member("java/lang/Object",name,desc,field,seen);
        if(!seen.add(owner))return false;
        ClassNode c=classes.get(owner);if(c==null)return false;
        if(field){for(FieldNode f:c.fields)if(f.name.equals(name)&&f.desc.equals(desc))return true;}
        else{for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc))return true;}
        if(name.equals("<init>"))return false;
        if(c.superName!=null && member(c.superName,name,desc,field,seen))return true;
        for(String i:c.interfaces)if(member(i,name,desc,field,seen))return true;
        return false;
    }
    static void reference(String from,String owner,String name,String desc,boolean field) {
        references++;
        if(!member(owner,name,desc,field,new HashSet<String>()))
            missing.add(from+" -> "+owner+"."+name+desc);
    }
    public static void main(String[] args)throws Exception {
        load(args[0],false);
        for(int i=1;i<args.length;i++)load(args[i],true);
        for(ClassNode c:installed.values())for(MethodNode m:c.methods)for(AbstractInsnNode n:m.instructions) {
            if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;reference(c.name,v.owner,v.name,v.desc,false);}
            if(n instanceof FieldInsnNode){FieldInsnNode v=(FieldInsnNode)n;reference(c.name,v.owner,v.name,v.desc,true);}
            if(n instanceof TypeInsnNode){String t=((TypeInsnNode)n).desc;if(!t.startsWith("[")&&!classes.containsKey(t))missing.add(c.name+" -> type "+t);}
            if(n instanceof InvokeDynamicInsnNode)throw new AssertionError("invokedynamic");
        }
        for(String s:missing)System.err.println(s);
        if(!missing.isEmpty())throw new AssertionError("unresolved references: "+missing.size());
        System.out.println("{\"installed_classes\":"+installed.size()+",\"member_references\":"+references+",\"unresolved\":0,\"duplicate_classes\":0,\"class_major\":46}");
    }
}

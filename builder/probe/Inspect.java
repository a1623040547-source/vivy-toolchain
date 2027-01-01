import java.io.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;

/** Compare declarations only. A missing declaration may be inherited. */
final class Inspect extends ClassVisitor {
    private String owner, outer;
    private final boolean descriptors;

    Inspect(boolean descriptors) {
        super(Opcodes.ASM9);
        this.descriptors = descriptors;
    }
    private final Set<String> surface = new TreeSet<>();

    public void visit(int v, int access, String name, String sig, String parent, String[] interfaces) {
        owner = name;
        outer = null;
        surface.add(name);
    }
    public void visitInnerClass(String name, String enclosing, String simple, int flags) {
        if (name.equals(owner) && (flags & Opcodes.ACC_STATIC) == 0) outer = enclosing;
    }
    public FieldVisitor visitField(int access, String name, String desc, String sig, Object value) {
        if ((access & (Opcodes.ACC_PUBLIC | Opcodes.ACC_PROTECTED)) != 0)
            surface.add(owner + " " + name + (descriptors ? ":" + desc : ""));
        return null;
    }
    public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] thrown) {
        if ((access & (Opcodes.ACC_PUBLIC | Opcodes.ACC_PROTECTED)) != 0) {
            StringJoiner args = new StringJoiner(",", owner + " " + name + "(", ")");
            Type[] types = Type.getArgumentTypes(desc);
            int start = name.equals("<init>") && outer != null && types.length > 0
                && types[0].equals(Type.getObjectType(outer)) ? 1 : 0;
            for (int i = start; i < types.length; i++)
                args.add(types[i].getClassName().replace('$', '.'));
            surface.add(descriptors ? owner + " " + name + desc : args.toString());
        }
        return null;
    }

    public static void main(String[] args) throws IOException {
        Inspect inspect = new Inspect(args.length > 1);
        try (ZipFile source = new ZipFile(args[0])) {
            for (ZipEntry entry : Collections.list(source.entries())) {
                if (!entry.getName().endsWith(".class")) continue;
                try (InputStream stream = source.getInputStream(entry)) {
                    new ClassReader(stream).accept(inspect, ClassReader.SKIP_CODE);
                }
            }
        }
        inspect.surface.forEach(System.out::println);
    }
}

import java.io.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;

/** Compare declarations only. A missing declaration may be inherited. */
final class Inspect extends ClassVisitor {
    private String owner;
    private final boolean descriptors;

    Inspect(boolean descriptors) {
        super(Opcodes.ASM9);
        this.descriptors = descriptors;
    }
    private final Set<String> surface = new TreeSet<>();

    public void visit(int v, int access, String name, String sig, String parent, String[] interfaces) {
        owner = name;
        surface.add(name);
    }
    public FieldVisitor visitField(int access, String name, String desc, String sig, Object value) {
        if ((access & (Opcodes.ACC_PUBLIC | Opcodes.ACC_PROTECTED)) != 0)
            surface.add(owner + " " + name + (descriptors ? ":" + desc : ""));
        return null;
    }
    public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] thrown) {
        if ((access & (Opcodes.ACC_PUBLIC | Opcodes.ACC_PROTECTED)) != 0) {
            StringJoiner args = new StringJoiner(",", owner + " " + name + "(", ")");
            for (Type t : Type.getArgumentTypes(desc)) args.add(t.getClassName().replace('$', '.'));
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

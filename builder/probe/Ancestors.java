import java.io.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;

/** Follow non-public implementation classes without exposing them in the stub API. */
final class Ancestors implements AutoCloseable, Opcodes {
    private final Map<String,ZipFile> index = new HashMap<>();
    private final Set<ZipFile> files = new LinkedHashSet<>();
    private final Set<String> allow;
    private ZipFile legacy;

    Ancestors(String[] sources, Set<String> allow) throws IOException {
        this.allow = allow;
        for (String src : sources) {
            ZipFile zip = new ZipFile(src);
            files.add(zip);
            legacy = zip;
            for (ZipEntry e : Collections.list(zip.entries())) {
                String n = e.getName();
                if (n.endsWith(".class")) index.putIfAbsent(n.replaceFirst("^classes/", ""), zip);
            }
        }
    }

    private ClassReader read(String owner) {
        String name = owner + ".class";
        ZipFile file = index.get(name);
        if (file == null) return null;
        ZipEntry entry = file.getEntry(name);
        if (entry == null) entry = file.getEntry("classes/" + name);
        try (var stream = file.getInputStream(entry)) {
            return new ClassReader(stream);
        } catch (IOException ex) { throw new UncheckedIOException(ex); }
    }

    boolean overrides(ClassReader child, String name, String desc, Set<String> visited) {
        List<String> parents = new ArrayList<>(Arrays.asList(child.getInterfaces()));
        if (child.getSuperName() != null) parents.add(child.getSuperName());
        for (String owner : parents) {
            if (!visited.add(owner)) continue;
            ClassReader parent = read(owner);
            if (parent == null) continue;
            if (allow.contains(owner + " " + name)) {
                boolean[] declared = { false };
                visit(parent, new ClassVisitor(ASM9) {
                    public MethodVisitor visitMethod(int flags, String n, String d, String sig, String[] ex) {
                        if ((flags & (ACC_PUBLIC | ACC_PROTECTED)) != 0 && name.equals(n) && desc.equals(d))
                            declared[0] = true;
                        return null;
                    }
                });
                if (declared[0]) return true;
            }
            if (overrides(parent, name, desc, visited)) return true;
        }
        return false;
    }

    String visibleParent(String parent) {
        while (parent != null && !allow.contains(parent)) {
            ClassReader reader = read(parent);
            if (reader == null) return "java/lang/Object";
            parent = reader.getSuperName();
        }
        return parent;
    }

    private static void visit(ClassReader r, ClassVisitor visitor) {
        r.accept(visitor, ClassReader.SKIP_CODE | ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
    }

    void inherited(String name, ClassVisitor visitor, Set<String> visited) {
        if (name == null || !visited.add(name) || allow.contains(name)) return;
        ClassReader r = read(name);
        if (r == null) return;
        visit(r, visitor);
        for (String i : r.getInterfaces()) inherited(i, visitor, visited);
        inherited(r.getSuperName(), visitor, visited);
    }

    void legacyJava(String name, ClassVisitor visitor) {
        if (!name.startsWith("java/")) return;
        var entry = legacy.getEntry(name + ".class");
        if (entry == null) return;
        try (var stream = legacy.getInputStream(entry)) {
            visit(new ClassReader(stream), visitor);
        } catch (IOException ex) { throw new UncheckedIOException(ex); }
    }

    public void close() throws IOException {
        for (ZipFile file : files) file.close();
    }
}

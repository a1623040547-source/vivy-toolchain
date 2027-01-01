import java.io.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;

/** Local analysis only. Never emit SDK class bytes. */
final class Resolve implements Opcodes {
    record Member(int access, Object value) {}
    static final class Api extends ClassVisitor {
        int classAccess;
        String name;
        String parent;
        String[] interfaces;
        final Map<String, Member> members = new HashMap<>();
        Api() { super(ASM9); }
        public void visit(int v, int flags, String n, String sig, String p, String[] i) {
            classAccess = flags;
            name = n;
            parent = p;
            interfaces = i;
        }
        public FieldVisitor visitField(int flags, String n, String d, String sig, Object value) {
            members.put(n + ":" + d, new Member(flags, value));
            return null;
        }
        public MethodVisitor visitMethod(int flags, String n, String d, String sig, String[] ex) {
            members.put(n + d, new Member(flags, null));
            return null;
        }
    }

    static Map<String,Api> read(String file) throws IOException {
        var result = new TreeMap<String,Api>();
        try (var zip = new ZipFile(file)) {
            for (var entry : Collections.list(zip.entries())) {
                if (!entry.getName().endsWith(".class")) continue;
                var api = new Api();
                try (var stream = zip.getInputStream(entry)) {
                    new ClassReader(stream).accept(api, ClassReader.SKIP_CODE | ClassReader.SKIP_DEBUG);
                }
                result.put(api.name, api);
            }
        }
        return result;
    }

    static Member find(Map<String,Api> tree, String owner, String key, Set<String> visited) {
        if (owner == null || !visited.add(owner)) return null;
        var api = tree.get(owner);
        if (api == null) return null;
        var direct = api.members.get(key);
        if (direct != null || key.startsWith("<")) return direct;
        boolean field = key.contains(":");
        if (!field) {
            var inherited = find(tree, api.parent, key, visited);
            if (inherited != null) return inherited;
        }
        for (String i : api.interfaces) {
            var inherited = find(tree, i, key, visited);
            if (inherited != null && (field || (inherited.access & ACC_STATIC) == 0)) return inherited;
        }
        return field ? find(tree, api.parent, key, visited) : null;
    }

    static void audit(String direction, Map<String,Api> from, Map<String,Api> to) {
        for (var api : from.values()) {
            for (var key : new TreeSet<>(api.members.keySet())) {
                var m = api.members.get(key);
                if ((m.access & (ACC_PUBLIC | ACC_PROTECTED)) == 0) continue;
                var other = find(to, api.name, key, new HashSet<>());
                boolean field = key.contains(":");
                String reason;
                if (other == null) {
                    if (!field && (m.access & ACC_BRIDGE) != 0) reason = "bridge";
                    else if ((m.access & ACC_SYNTHETIC) != 0) reason = "synthetic";
                    else reason = field ? "field" : "method";
                } else if ((other.access & (ACC_PUBLIC | ACC_PROTECTED)) == 0 ||
                           ((m.access & ACC_PUBLIC) != 0 && (other.access & ACC_PUBLIC) == 0)) reason = "visibility";
                else if (((other.access ^ m.access) & ACC_STATIC) != 0) reason = "static";
                else if (field && !Objects.equals(m.value, other.value)) reason = "constant";
                else if (!field && (other.access & ACC_ABSTRACT) != 0 && (m.access & ACC_ABSTRACT) == 0)
                    reason = "abstract";
                else if (!field && (other.access & ACC_FINAL) != 0 && (m.access & ACC_FINAL) == 0)
                    reason = (api.classAccess & ACC_FINAL) == 0 ? "final" : "final-owner";
                else if (!to.get(api.name).members.containsKey(key)) reason = "inherited";
                else continue;
                System.out.println(direction+"\t"+reason+"\t"+api.name+"\t"+key);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        var sdk = read(args[0]);
        var probe = read(args[1]);
        audit("missing", sdk, probe);
        audit("extra", probe, sdk);
    }
}

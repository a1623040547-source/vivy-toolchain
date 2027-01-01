import java.nio.file.*;
public class Check {
 public static void premain(String args) throws Exception {
  var lib = Path.of("jre/lib/libiconv.so").toRealPath().toString();
  if (!Files.readString(Path.of("/proc/self/maps")).contains(lib)) throw new AssertionError(lib);
  System.out.println("Loaded "+lib);
 }
}

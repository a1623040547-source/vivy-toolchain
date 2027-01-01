package app.vivy.components;

import java.io.File;
import java.nio.file.Files;

/** Fetch a published revision using the host cache, then prohibit all network access. */
public final class ReleaseReadback {
    public static void main(String[] args) throws Exception {
        ComponentCache.Role role = ComponentCache.Role.valueOf(args[0]);
        int revision = Integer.parseInt(args[1]);
        long bytes = Long.parseLong(args[2]);
        String sha = args[3];
        File root = Files.createDirectory(new File(args[4]).toPath()).toFile();
        File ready = new ComponentCache(root).prepare(role, revision, bytes, sha);
        ComponentCache offline = new ComponentCache(root, url -> {
            throw new AssertionError("Attempted network access on warm cache");
        });
        File cached = offline.prepare(role, revision, bytes, sha);
        if (!ready.equals(cached) || cached.length() != bytes) throw new AssertionError("Cache mismatch");
        System.out.println(ready);
    }
}

package app.vivy.components;

import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import static app.vivy.components.ComponentCache.Role.*;

public final class ComponentCacheTest {
    private static class Response extends HttpURLConnection {
        final byte[] body;
        final String range;
        Response(URL u, int status, String header, byte[] body) {
            super(u); responseCode=status; range=header; this.body=body;
        }
        public int getResponseCode() { return responseCode; }
        public String getHeaderField(String field) { return range; }
        public long getContentLengthLong() { return -1; }
        public InputStream getInputStream() { return new ByteArrayInputStream(body); }
        public boolean usingProxy() { return false; }
        public void connect() {}
        public void disconnect() {}
    }

    interface Check { void run() throws IOException; }
    private static void reject(Check action, String message) {
        try { action.run(); throw new AssertionError("Expected "+message); }
        catch (IOException e) { if (!e.getMessage().contains(message)) throw new AssertionError(e); }
    }

    public static void main(String[] args) throws Exception {
        File root=Files.createTempDirectory(Paths.get(args.length==0 ? System.getProperty("java.io.tmpdir") : args[0]),"component-cache").toFile();
        byte[] data = new byte[300001];
        new Random(14).nextBytes(data);
        StringBuilder hex = new StringBuilder();
        for (byte b:MessageDigest.getInstance("SHA-256").digest(data)) hex.append(String.format("%02x",b));
        String pin=hex.toString();
        byte[] head=Arrays.copyOfRange(data,0,8192), tail=Arrays.copyOfRange(data,8192,data.length);
        ComponentCache broken=new ComponentCache(root,u -> new Response(u,200,null,head));
        reject(() -> broken.prepare(BUILDER,1,data.length,pin),"Interrupted");
        reject(() -> new ComponentCache(root,u -> new Response(u,206,"bytes 0-9/10",tail))
            .prepare(BUILDER,1,data.length,pin),"range");
        Response[] actual = new Response[1];
        ComponentCache resumed=new ComponentCache(root,u -> actual[0]=new Response(u,206,"bytes 8192-300000/300001",tail));
        File ready=resumed.prepare(BUILDER,1,data.length,pin);
        if (!"bytes=8192-".equals(actual[0].getRequestProperty("Range"))) throw new AssertionError();
        ComponentCache offline=new ComponentCache(root,u -> {throw new IOException("Offline");});
        if (!ready.equals(offline.prepare(BUILDER,1,data.length,pin))) throw new AssertionError();
        reject(() -> offline.prepare(RUNTIME,1,data.length,pin),"Offline");
        Files.write(ready.toPath(),new byte[data.length]);
        reject(() -> offline.prepare(BUILDER,1,data.length,pin),"Offline");
        reject(() -> new ComponentCache(root,u -> new Response(u,302,"https://example.com/test",head))
            .prepare(RUNTIME,1,data.length,pin),"origin");
        reject(() -> new ComponentCache(root,u -> new Response(u,200,null,new byte[data.length]))
            .prepare(RUNTIME,1,data.length,pin),"digest");
        reject(() -> broken.prepare(RUNTIME,1,data.length,pin),"Interrupted");
        File restored=new ComponentCache(root,u -> new Response(u,200,null,data)).prepare(RUNTIME,1,data.length,pin);
        if (!Arrays.equals(data,Files.readAllBytes(restored.toPath()))) throw new AssertionError();
        Files.delete(restored.toPath());
        for (String leaf : new String[]{"builder","runtime",""}) Files.delete(root.toPath().resolve("components").resolve(leaf));
        Files.delete(root.toPath());
        System.out.println("Interrupted, resumed, offline, role isolation, redirect, corruption and restart checks passed");
    }
}

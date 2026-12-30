package app.vivy.components;

import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;

/** Worker-thread staging only. Inputs come from the trusted host, never a model response. */
public final class ComponentCache {
    public enum Role { BUILDER, RUNTIME }
    interface Source { HttpURLConnection open(URL url) throws IOException; }
    private final File root;
    private final Source source;

    public ComponentCache(File privateCache) {
        this(privateCache, url -> (HttpURLConnection)url.openConnection());
    }

    ComponentCache(File privateCache, Source source) {
        root = new File(privateCache, "components");
        this.source = source;
    }

    private static boolean verified(File file, long size, String pin) throws IOException {
        if (!file.isFile() || file.length()!=size) return false;
        MessageDigest md;
        try { md = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException impossible) { throw new AssertionError(impossible); }
        try (InputStream in = new FileInputStream(file)) {
            byte[] buf = new byte[131072];
            for (int n;(n=in.read(buf))!=-1;) md.update(buf,0,n);
        }
        StringBuilder hex = new StringBuilder();
        for (byte b:md.digest()) hex.append(String.format(Locale.ROOT,"%02x",b));
        return pin.contentEquals(hex);
    }

    public File prepare(Role role, int revision, long size, String pin) throws IOException {
        if (revision<1 || size<1 || size>512L*1024*1024 || !pin.matches("[0-9a-f]{64}"))
            throw new IllegalArgumentException("Invalid component pin");
        synchronized (role) {
            String id = role.name().toLowerCase(Locale.ROOT);
            Path dir = Files.createDirectories(new File(root,id).toPath());
            File ready = dir.resolve(pin+".apk").toFile();
            if (verified(ready,size,pin)) return ready;
            Files.deleteIfExists(ready.toPath());
            File part = dir.resolve(pin+".part").toFile();
            if (part.length()>size) Files.delete(part.toPath());
            if (part.length()<size) {
                URL url = new URL("https://github.com/a1623040547-source/vivy-toolchain/releases/download/"
                    +id+"-v"+revision+"/"+id+".apk");
                fetch(url,part,size);
            }
            if (!verified(part,size,pin)) {
                Files.deleteIfExists(part.toPath());
                throw new IOException("Component digest mismatch");
            }
            Files.move(part.toPath(),ready.toPath(),StandardCopyOption.ATOMIC_MOVE);
            return ready;
        }
    }

    private void fetch(URL url, File part, long size) throws IOException {
        long offset = part.length();
        for (int hop=0;hop<4;hop++) {
            if (!"https".equals(url.getProtocol()) || url.getUserInfo()!=null ||
                (url.getPort()!=-1 && url.getPort()!=443) ||
                !Arrays.asList("github.com","release-assets.githubusercontent.com").contains(url.getHost()))
                throw new IOException("Unexpected release origin");
            HttpURLConnection c = source.open(url);
            try {
                c.setInstanceFollowRedirects(false);
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                c.setRequestProperty("Accept-Encoding","identity");
                if (offset>0) c.setRequestProperty("Range","bytes="+offset+"-");
                int status = c.getResponseCode();
                if (status==301 || status==302 || status==303 || status==307 || status==308) {
                    String location = c.getHeaderField("Location");
                    if (location==null) throw new IOException("Missing redirect");
                    url = new URL(url,location);
                    continue;
                }
                if (status==200) offset=0;
                else if (status!=206) throw new IOException("Release HTTP "+status);
                else if (!("bytes "+offset+"-"+(size-1)+"/"+size).equals(c.getHeaderField("Content-Range")))
                    throw new IOException("Unexpected release range");
                long n = c.getContentLengthLong();
                if (n>=0 && n!=size-offset) throw new IOException("Unexpected release length");
                try (InputStream in=c.getInputStream(); FileOutputStream out=new FileOutputStream(part,offset>0)) {
                    byte[] buf = new byte[131072];
                    while (offset<size) {
                        int count=in.read(buf,0,(int)Math.min(size-offset,buf.length));
                        if (count<0) throw new EOFException("Interrupted release");
                        out.write(buf,0,count);
                        offset+=count;
                    }
                    if (in.read()!=-1) {
                        out.getChannel().truncate(0);
                        throw new IOException("Oversized release");
                    }
                    out.getFD().sync();
                }
                return;
            } finally { c.disconnect(); }
        }
        throw new IOException("Too many release redirects");
    }
}

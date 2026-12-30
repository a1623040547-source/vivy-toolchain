package trial;

import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.lang.reflect.*;
import java.nio.file.Files;
import java.util.*;
import java.util.zip.ZipFile;

public final class ComponentTrial extends Instrumentation {
    public void onCreate(Bundle args) { super.onCreate(args); start(); }

    private static Object run(Class<?> type, Object obj, String name, Class<?>[] types, Object... args) throws Exception {
        Method m = type.getDeclaredMethod(name, types);
        m.setAccessible(true);
        return m.invoke(obj, args);
    }

    public void onStart() {
        Bundle data = new Bundle();
        try {
            Context ctx = getTargetContext();
            app.vivy.components.ComponentCacheTest.main(new String[]{ctx.getCacheDir().getAbsolutePath()});
            data.putString("cacheChecks","passed");
            ClassLoader loader = ctx.getClassLoader();
            Class<?> inputs = loader.loadClass("app.vivy.android.ComponentInputs");
            File runtime = (File) run(inputs,null,"runtime",new Class<?>[]{Context.class},ctx);
            data.putString("runtime",runtime.getAbsolutePath());
            Class<?> engine = loader.loadClass("app.vivy.android.Engine");
            Class<?> progress = loader.loadClass(engine.getName()+"$Progress");
            Object listener = Proxy.newProxyInstance(loader,new Class<?>[]{progress},(obj,m,args) -> null);
            Constructor<?> constructor = engine.getDeclaredConstructor(Context.class,progress,File.class);
            constructor.setAccessible(true);
            File job = Files.createTempDirectory(ctx.getCacheDir().toPath(),"builder-trial").toFile();
            Object e = constructor.newInstance(ctx,listener,job);
            Field bin = engine.getDeclaredField("bin");
            bin.setAccessible(true);
            File dir = (File) bin.get(e);
            data.putString("builder",dir.getAbsolutePath());
            if (!runtime.canExecute() || !new File(dir,"libjrun.so").canExecute()) throw new Exception("Missing component");
            String sdk = run(engine,e,"tools",new Class<?>[]{})+"/android/android.jar";
            File values = new File(job,"res/values");
            if (!values.mkdirs()) throw new Exception("Cannot create resources");
            Files.write(new File(values,"test.xml").toPath(),"<resources><string name='trial'>Ready</string></resources>".getBytes("UTF-8"));
            run(engine,e,"run",new Class<?>[]{List.class},Arrays.asList(new File(dir,"libaapt2.so").getPath(),
                "compile","--dir",values.getParent(),"-o","resources.zip"));
            long resources = new File(job,"resources.zip").length();
            if(resources < 32) throw new Exception("AAPT2 failed");
            data.putLong("resourceBytes", resources);
            File src = new File(job,"src"), r = new File(job,"r");
            if(!src.mkdir() || !r.mkdir()) throw new Exception("Cannot create workspace");
            Files.write(new File(src,"Program.java").toPath(),"public class Program { public static int result() {return 1218;} }".getBytes("UTF-8"));
            File out = (File) run(engine,e,"compile",new Class<?>[]{File.class,File.class,String.class,String.class,List.class},
                src,r,sdk,sdk,Collections.emptyList());
            byte[] dex = Files.readAllBytes(new File(out,"classes.dex").toPath());
            if(dex.length<112 || !new String(dex,"ISO-8859-1").contains("LProgram;"))throw new Exception("Unexpected DEX");
            data.putInt("dexBytes",dex.length);
            File host = new File(ctx.getApplicationInfo().sourceDir);
            try (ZipFile parent = new ZipFile(host)) {
                if (parent.getEntry("assets/compiler.bin") != null) {
                    File manifest = new File(job,"AndroidManifest.xml");
                    Files.write(manifest.toPath(),"<manifest package='app.vivy.trial'><application/></manifest>".getBytes("UTF-8"));
                    File assets = new File(job,"assets");
                    if (!assets.mkdir()) throw new Exception("Cannot create assets");
                    Files.write(new File(assets,"source.json").toPath(),"{}".getBytes("UTF-8"));
                    File linked = new File(job,"linked.apk"), packed = new File(job,"packed.apk");
                    run(engine,e,"run",new Class<?>[]{List.class},Arrays.asList(new File(dir,"libaapt2.so").getPath(),
                        "link","--manifest",manifest.getPath(),"-I",sdk,"-A",assets.getPath(),"-o",linked.getPath(),"resources.zip"));
                    run(loader.loadClass("app.vivy.android.PersonalPackage"),null,"pack",
                        new Class<?>[]{File.class,File.class,File.class,File.class,File.class},
                        host,linked,out,new File(sdk).getParentFile().getParentFile(),packed);
                    Class<?> contract = loader.loadClass("app.vivy.android.ProductContract");
                    try (ZipFile apk = new ZipFile(packed)) {
                        run(contract,null,"verifyPayload",new Class<?>[]{ZipFile.class,ZipFile.class},apk,parent);
                        if (apk.getEntry("assets/components.properties")==null) throw new Exception("Lost component manifest");
                        try {
                            run(contract,null,"verifyPayload",new Class<?>[]{ZipFile.class},apk);
                            throw new Exception("Accepted untrusted component manifest");
                        } catch (InvocationTargetException rejected) {
                            if (!(rejected.getCause() instanceof java.io.IOException)) throw rejected;
                        }
                    }
                    data.putLong("packedBytes",packed.length());
                }
            }
            finish(-1,data);
        } catch(Throwable ex) {
            while(ex.getCause()!=null)ex=ex.getCause();
            data.putString("error",ex.toString());
            finish(0,data);
        }
    }
}

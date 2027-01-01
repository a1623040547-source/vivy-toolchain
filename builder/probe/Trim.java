import org.objectweb.asm.*;
import java.util.*;
import java.util.zip.*;
import java.nio.file.*;
import java.io.*;
class Trim implements Opcodes {
 static Set<String> allow,members,seen=new TreeSet<>();
 static void add(ZipOutputStream out,String path,byte[] bytes)throws Exception{
  ZipEntry e=new ZipEntry(path);e.setTime(315532800000L);out.putNextEntry(e);out.write(bytes);out.closeEntry();
 }
 public static void main(String[] a)throws Exception{
  Map<String,List<String[]>> extensions=new HashMap<>();
  for(String row:Files.readAllLines(Path.of("extensions"))){
   String[] parts=row.split(" ");
   extensions.computeIfAbsent(parts[0],key->new ArrayList<>()).add(parts);
  }
  var modifiers=new HashMap<String,String>();
  for(String row:Files.readAllLines(Path.of("modifiers"))){
   String[] kv=row.split(" ",2);
   modifiers.put(kv[1],kv[0]);
  }
  var hiddenBridges=new HashSet<>(Files.readAllLines(Path.of("hidden-bridges")));
  var declaredFields=new HashSet<>(Files.readAllLines(Path.of("fields")));
  var exclude=new HashSet<>(Files.readAllLines(Path.of("exclude")));
  members=new HashSet<>(Files.readAllLines(Path.of("members")));
  allow=new TreeSet<>(Files.readAllLines(Path.of("allow")));
  try(var hierarchy=new Ancestors(a,allow);var out=new ZipOutputStream(new FileOutputStream("slim.jar"))){
   for(String src:a)try(var z=new ZipFile(src)){
    for(var e:Collections.list(z.entries())){
     String path=e.getName().replaceFirst("^classes/","");
     if(!path.endsWith(".class"))continue;
     String c=path.substring(0,path.length()-6);
     if(!allow.contains(c)||!seen.add(c))continue;
     ClassReader r=new ClassReader(z.getInputStream(e));
     ClassWriter w=new ClassWriter(0);
     r.accept(new ClassVisitor(ASM9,w){
      final Set<String> fields=new HashSet<>();
      final Set<String> methods=new HashSet<>();
      String enclosing;
      public void visitEnd(){
       ClassVisitor target=this;
       ClassVisitor donor=new ClassVisitor(ASM9){
        public FieldVisitor visitField(int a,String n,String d,String s,Object v){
         return target.visitField(a,n,d,null,v);
        }
        public MethodVisitor visitMethod(int a,String n,String d,String s,String[] ex){
         if(n.startsWith("<"))return null;
         return target.visitMethod(a&~ACC_ABSTRACT,n,d,null,null);
        }
       };
       var visited=new HashSet<String>();
       hierarchy.inherited(r.getSuperName(),donor,visited);
       for(String i:r.getInterfaces())hierarchy.inherited(i,donor,visited);
       hierarchy.legacyJava(c,donor);
       for(String[] spec:extensions.getOrDefault(c,List.of())){
        int flags=Integer.parseInt(spec[1]);
        if(spec[3].startsWith("("))visitMethod(flags,spec[2],spec[3],null,null);
        else visitField(flags,spec[2],spec[3],null,null);
       }
       super.visitEnd();
      }
      public void visit(int v,int access,String n,String sig,String parent,String[] ifs){
       if(parent!=null&&!allow.contains(parent)){parent=hierarchy.visibleParent(parent);sig=null;}
       if(sig!=null)for(String i:ifs)if(!allow.contains(i))sig=sig.replace("L"+i+";","");
       if(c.equals("android/annotation/FlaggedApi"))access&=~ACC_PUBLIC;
       w.visit(V17,access,n,sig,parent,Arrays.stream(ifs).filter(allow::contains).toArray(String[]::new));
      }
      public void visitInnerClass(String name,String owner,String simple,int access){
       if(c.equals(name)&&owner!=null&&(access&ACC_STATIC)==0)enclosing=owner;
       if(allow.contains(name))super.visitInnerClass(name,owner,simple,access);
      }
      public void visitNestMember(String member){}
      public void visitPermittedSubclass(String member){}
      public AnnotationVisitor visitAnnotation(String d,boolean v){return null;}
      public FieldVisitor visitField(int a,String n,String d,String s,Object val){
       if((a&5)!=0 && !exclude.contains(c+" "+n+":"+d) && declaredFields.contains(c+" "+n)&&fields.add(n))w.visitField(a,n,d,s,val).visitEnd();
       return null;
      }
      public MethodVisitor visitMethod(int a,String n,String d,String s,String[] ex){
       if((a&5)==0 || exclude.contains(c+" "+n+d))return null;
       boolean erasedBridge=Boolean.getBoolean("probe.binary") && (a&ACC_BRIDGE)!=0 && (a&ACC_SYNTHETIC)!=0
           && hierarchy.overrides(r,n,d,new HashSet<>());
       String flags=modifiers.get(c+" "+n+d);
       if(flags!=null){
        a&=~(ACC_ABSTRACT|ACC_FINAL);
        if(flags.equals("abstract"))a|=ACC_ABSTRACT;
        if(flags.equals("final"))a|=ACC_FINAL;
       }
       if(d.endsWith(")Ljava/lang/AbstractStringBuilder;") ||
           hiddenBridges.contains(c+" "+n+d))return null;
       for(String[] spec:extensions.getOrDefault(c,List.of())){
        if(n.equals(spec[2])&&spec[3].startsWith(d.substring(0,d.indexOf(')')+1))){
         if(!d.equals(spec[3]))return null;
         a=Integer.parseInt(spec[1]);
        }
       }
       StringJoiner params=new StringJoiner(",",c+" "+n+"(",")");
       Type[] types=Type.getArgumentTypes(d);
       int start=n.equals("<init>")&&enclosing!=null&&types.length>0&&types[0].equals(Type.getObjectType(enclosing))?1:0;
       for(int i=start;i<types.length;i++)params.add(types[i].getClassName().replace('$','.'));
       if((!erasedBridge && !members.contains(params.toString())) || !methods.add(n+d))return null;
       if(c.equals("java/util/concurrent/locks/AbstractQueuedLongSynchronizer")&&n.equals("<init>")&&d.equals("()V"))
        a=(a&~ACC_PUBLIC)|ACC_PROTECTED;
       MethodVisitor m=w.visitMethod(a,n,d,s,ex);
       if((a&(ACC_NATIVE|ACC_ABSTRACT))==0){
        m.visitCode();m.visitInsn(ACONST_NULL);m.visitInsn(ATHROW);
        m.visitMaxs(1,(Type.getArgumentsAndReturnSizes(d)>>2));m.visitEnd();
       }
       return null;
      }
     },ClassReader.SKIP_CODE|ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
     add(out,path,w.toByteArray());
    }
   }
  }
  System.out.println("Classes: "+seen.size());allow.removeAll(seen);
  Files.write(Path.of("missing"),allow.stream().filter(n->!n.contains(" ")).toList());
 }
}

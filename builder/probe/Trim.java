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
  members=new HashSet<>(Files.readAllLines(Path.of("members")));
  allow=new TreeSet<>(Files.readAllLines(Path.of("allow")));
  try(var out=new ZipOutputStream(new FileOutputStream("slim.jar"))){
   for(String src:a)try(var z=new ZipFile(src)){
    for(var e:Collections.list(z.entries())){
     String path=e.getName().replaceFirst("^classes/","");
     if(!path.endsWith(".class"))continue;
     String c=path.substring(0,path.length()-6);
     if(!allow.contains(c)||!seen.add(c))continue;
     ClassReader r=new ClassReader(z.getInputStream(e));
     ClassWriter w=new ClassWriter(0);
     r.accept(new ClassVisitor(ASM9,w){
      public void visit(int v,int access,String n,String sig,String parent,String[] ifs){
       if(parent!=null&&!allow.contains(parent)){parent="java/lang/Object";sig=null;}
       if(sig!=null)for(String i:ifs)if(!allow.contains(i))sig=sig.replace("L"+i+";","");
       w.visit(V17,access,n,sig,parent,Arrays.stream(ifs).filter(allow::contains).toArray(String[]::new));
      }
      public void visitInnerClass(String name,String owner,String simple,int access){
       if(allow.contains(name))super.visitInnerClass(name,owner,simple,access);
      }
      public void visitNestMember(String member){}
      public void visitPermittedSubclass(String member){}
      public AnnotationVisitor visitAnnotation(String d,boolean v){return null;}
      public FieldVisitor visitField(int a,String n,String d,String s,Object val){
       if((a&5)!=0 && allow.contains(c+" "+n))w.visitField(a,n,d,s,val).visitEnd();
       return null;
      }
      public MethodVisitor visitMethod(int a,String n,String d,String s,String[] ex){
       if((a&5)==0 || !allow.contains(c+" "+n))return null;
       StringJoiner params=new StringJoiner(",",c+" "+n+"(",")");
       for(Type t:Type.getArgumentTypes(d))params.add(t.getClassName().replace('$','.'));
       if(!members.contains(params.toString()))return null;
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

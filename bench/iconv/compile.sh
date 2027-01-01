set -eu
cd "$1"
export JAVA_HOME="$PWD/jre" LD_LIBRARY_PATH="$PWD/jre/lib:$PWD/jre/lib/server" TMPDIR="$PWD"
test -f jre/bin/java
jvm() {
 jre/bin/java -Xms96m -Xmx960m -XX:ActiveProcessorCount=3 -Djava.io.tmpdir="$PWD" -Duser.home="$PWD" -Dfile.encoding=UTF-8 -Dkotlin.colors.enabled=false -Djava.awt.headless=true -Didea.io.use.nio2=true -Dkotlin.cli.jvm.useFastJarFileSystem=false "$@"
}
jvm -javaagent:Check.jar -classpath 'compiler/*' org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -no-jdk -jvm-target 17 -cp android-probe.jar:compiler/kotlin-stdlib-2.2.21.jar Surface.kt -d compiled
jvm -m jdk.compiler/com.sun.tools.javac.Main -source 8 -target 8 -proc:none -Xlint:-options -bootclasspath android-probe.jar -d compiled NetworkSurface.java
ls -l compiled/*.class

# vivy-toolchain

Feasibility baseline for two independently released Android components in one repository. Local trials only. No public component APKs.

## Reproduce

Run `python3 measure.py Vivy-1.0.0-1197.apk` with Python 3.9+ on a trusted local APK. Compare [1197.json](1197.json) and the APK hash. [Host baseline](https://github.com/a1623040547-source/Vivy/tree/6268fddff513774651a7500184a44e8e75f421ea) targets API 36, minimum 28, arm64-v8a.

| Measurement | Bytes |
| --- | ---: |
| Signed APK including container overhead | 139,674,042 |
| Compiler group including signing support | 71,362,475 |
| Android Codex executable | 57,821,696 |
| Arithmetic remainder only | 10,489,871 |

The remainder includes existing ZIP overhead and Git. It excludes future bootstrap and IPC code. Signing support may need to stay in the host. Measure a real signed build before reporting savings.

## Dependencies

- **Builder.** `services/mobile-builder/package.py` assembles the SDK inputs. LocalBuild → CompileService → Engine uses AAPT2, Java 17, Kotlin and D8. Keep DeviceSigner, private keys and PackageInstaller in Vivy. PersonalPackage currently copies the kit and executables. Update its packaging contract together with ProductContract and SelfUpdateTest before removing either payload.
- **Runtime.** NativeCodex starts an executable over stdio, uses a sibling Git binary and requires working files, HOME and tool callbacks. The Android port pins [Codex f8cc658](https://github.com/openai/codex/tree/f8cc658d4616a071489aa0d2d67a04b57cb20412). Another package has its own UID. Test scoped project snapshots, revision-checked edits, Git and streamed tool events across IPC. Keep credentials and provider requests in the host.
- **Bootstrap limits.** Phone self-build copies these inputs. The filename probe found neither Cargo nor rustc nor Clang. The current port requires locked Rust dependencies, the Android target, NDK and CMake. The kit needs a JDK, SDK tools and packaging inputs. Separately test rebuilding each from source on Android. Until proven, report the missing build target and allow verified external builds from the same revision.

## Proposed lifecycle

Use separate builder and runtime tags, signed APKs and release manifests on GitHub Releases. Pin each component's package, signer, digest, source revision, SDK range, ABI, protocol range and capabilities. Check license and provenance before publishing. Retain Codex Apache notices and dependency licenses. Verify Termux OpenJDK sources, patches and Classpath Exception obligations, AAPT2 dependencies, Kotlin, XZ and SDK redistribution terms including derived android.jar and D8. Obtain restricted inputs directly from official sources where permitted.

Open Vivy without either provider. At first chat, offer runtime preparation and retain the draft. Resolve the builder for compilation and previews using AAPT2. Include the JRE launcher libjrun.so with the builder. A host coordinator downloads known assets, resumes only matching versions, verifies identity and requests Android installation. Expose progress, cancellation and recoverable errors. Use signed, caller-verified Binder services with scoped file descriptors. Never execute downloaded files in writable directories.

Give the Agent a dedicated local Git checkout with separate candidate worktrees. Pin active jobs to a component pair and project revision. Build changes against the last known good providers. Stage candidates under distinct installable slot identities so Android cannot replace the running package. Keep caches separate by component, slot, version and ABI. Require a compatible handshake and a smoke test before explicit activation. Persist the switch and task checkpoints atomically. Drain existing jobs on their pinned slot. Roll back new jobs by switching the pointer, without APK downgrade or replaying uncertain effects. Host updates ship neither component.

## Acceptance experiments

1. Start without providers, prepare a first chat, cancel or interrupt download, resume, then reopen offline. Reject bad signer, digest, ABI or protocol before activation.
2. Compare one fixed project across builders, including resources, Git changes, signing identity, install and launch. Compare one conversation across runtimes including cancellation, callbacks and persisted task ownership.
3. Upgrade each slot independently during active work. Interrupt activation and restore the prior selection. Verify host self-update excludes both components. Record signed sizes, installed storage, memory and cold/warm latency.
4. Attempt locked builds of the runtime and builder inputs separately on an isolated phone. Record missing dependencies and the first failed step. A successful host build alone proves neither.

## Signed host size experiment

[Build 1216](https://github.com/a1623040547-source/Vivy/tree/29ca96a4f2326213f551c71b3f25e03e75f1921c) produced a 139,717,282-byte release and an 11,095,740-byte signed packaging probe. [Recorded comparison](1216-probe.json). Both include Git, signing and XZ libraries, source assets and notices. The probe omits the compiler bundle, its ID, compiler payload, AAPT2, JVM launcher and Codex executable.

Use a clean checkout with both submodules and the same prepared official build inputs as the full build. Set `VIVY_OUT` to a fresh absolute path ending in `/host-size-probe`. Keep `VIVY_CODE=1216`. Add `-I /absolute/path/to/size-probe.gradle` to the normal Gradle `assembleRelease` invocation. With Android Build Tools on PATH, run `python3 verify_probe.py FULL.apk PROBE.apk`. The comparison checks both package IDs, signing certificates, version, ZIP integrity, exact entry removals, retained inputs and the 30 MB ceiling.

Keep this experiment local. **Do not install or distribute the probe.** The suffix distinguishes it from a host update, but manifest authorities are shared. Startup without components, download size, installation, offline use, IPC, recovery and self-update require a functional provider implementation and separate device tests.

## Runtime source and notices

Use the [unmodified nucleo archive](https://codeload.github.com/helix-editor/nucleo/tar.gz/4253de9faabb4e5c6d81d946a5e35a90f87347ee) from the Android port build cache as ARCHIVE. The runtime APK includes that entire source archive and RUNTIME-NOTICES.txt under assets. Open the APK as ZIP to retrieve both. Original licenses govern these materials. Older trials without the supplement cannot be reused as a verified runtime.

Run `python3.13 registry.py PORT_ROOT | cmp - REGISTRY-NOTICES.txt` in the offline Android port environment after sourcing its env.sh. The replay verifies the upstream lock, registry archives, declared licenses, available VCS revisions and Cargo graph. It includes openssl-src from the Android build, absent from the earlier tree. The packager checks the resulting asset before signing and after reopening the archive.

[Registry review](registry-review.tsv) tracks 75 original gaps. Apache-crate-no-NOTICE means the locked crate archive has no standalone NOTICE file. It makes no claim about other upstream distributions. MIT-text identifies pinned license text. Run `python3.13 bindings.py PORT_ROOT` on the original release checkout. It checks the release ELF, generated Rust and generator inputs. Protoc creates a descriptor from the Codex schema without imports. Prost and tonic generate Rust. Inflector converts identifiers in schemafy. [Binding notices](BINDING-NOTICES.txt) include the build tool licenses and both Microsoft terms. The DAP JSON matches the linked revision after CRLF normalization. The wrapper names an author and declares MIT but supplies no standalone copyright line. Confirm attribution sufficiency before distribution. Do not release binaries with unresolved obligations.

## Installed component trial

Use a disposable arm64 emulator with synthetic data only. Unlike the sizing probe, this build replaces the development app. Never distribute it. Use the Android SDK build tools on PATH.

1. Run `python3 providers.py FULL_APK V1 --sha256 TRUSTED_SHA256 --identity PUBLIC_DEV_P12 --nucleo-source ARCHIVE`. Repeat into V2 with `--builder-version 2 --runtime-version 2 --previous V1`. Use the same verified full APK for both.
2. Build the Vivy experiment/component1218 branch with `-I /absolute/path/to/component-trial.gradle`, VIVY_COMPONENT_PINS pointing at V2/components.properties and a dedicated VIVY_OUT ending in /component-trial. Install the signed trial and the two V1 APKs on LocalOnly5758.
3. Run `bash bench/run.sh PUBLIC_DEV_P12 ABSOLUTE_SCRATCH_DIR` after each change. Install runtime V2, then builder V2. Remove only those test V2 packages in the same order. Check the selected paths and unchanged host digest.

Android 37 trial 1219 (11,098,550 bytes) produced 420 bytes of compiled resources and 672 bytes of DEX at each pairing. V1 installers totalled 128,931,032 bytes separately. Both revisions contain identical payloads. The check exercises compilation and identifies the runtime path. It does not execute the generated DEX. Native processes inherit host access. Public development keys, manual provisioning and package removal are for laboratory testing only. Distribution rights, trusted production delivery and host self-updates are separate release requirements.

Trial 1220 retains compiler.bin for host packaging. The signed shell measures 11,323,163 bytes. The bench now requires a packedBytes result. It links synthetic resources and packages a test class, the kit runtime and a placeholder source manifest using the installed host. It verifies that the component pins are inherited and rejects the same package without the installed reference. The 10,186,508-byte unsigned fixture is not a self-built Vivy release.

## Cache contract

Call `ComponentCache.prepare(role, revision, bytes, sha256)` from a worker with a private cache directory and a host-trusted pin. This trial uses one process. Use a unique, immutable release per revision. The proposed release names are `builder-vN/builder.apk` and `runtime-vN/runtime.apk`. The cache resumes a partial file or restarts on HTTP 200. It rechecks length and digest before offline reuse. Only the verified cache path is returned. Installer consent, package identity checks, health checks and activation remain outside the cache.

Run `javac --release 11 -d OUT delivery/*.java` then `java -cp OUT app.vivy.components.ComponentCacheTest`. The Android bench runs the same fixtures. They inject HTTP responses locally and never contact GitHub. This code is not yet wired into a production host.

## ARM64 runtime v1

Use the [Android port](https://github.com/a1623040547-source/Vivy/tree/ee08003d307fb2479e728c63cbc0063d67fbd5e2/port)
with Codex f8cc658, Rust 1.101.0 and NDK r27d. Keep the unmodified port
and its cached registry archives as BASE. In a fresh copy with the same prepared
workspace, copy vendor/starlark-0.14.2 to starlark and run
`git apply --no-index /path/to/runtime.patch`. The patch removes the unused
DAP adapter and five dependencies. Starlark evaluation and inspection remain.

Source src/port/env.sh in the copy. Run
`bash src/port/release.sh codex-app-server --bin codex-app-server`, then
`python3.13 /path/to/runtime_v1.py BASE . ARCHIVE OUT` with the nucleo
archive described above. This produces an unsigned aligned APK. Its assets
include the patch, third-party notices, the Rust library and NDK notices,
and MPL sources. The upstream terms apply independently of this repository's license.
Use the dedicated runtime signer outside the checkout. Verify the signed file
on Android and pin its exact length, signer and digest in the host.

## Builder inputs

Run `python3 builder/verify.py SOURCE_DIR D8_JAR` on the six archives in
builder/sources.lock and Build Tools 36.0.0 D8. Include both notice files
in a future builder. Keep the source archives, Termux recipes and applicable
build scripts available with the corresponding binaries. This check does
not approve publication. Resolve relinking and the platform API input first.
The [prebuilt SDK notice](https://android.googlesource.com/platform/prebuilts/sdk/+/8c36435476cbaea0a4170a327e55dd4775cd60b9/NOTICE)
does not establish permission to redistribute the platform jar.

[Runtime v1](https://github.com/a1623040547-source/vivy-toolchain/releases/tag/runtime-v1)
has a [reviewed pin](runtime-v1.json). Verify a public readback with
`javac --release 11 -d OUT delivery/ComponentCache.java bench/ReleaseReadback.java`
and `java -cp OUT app.vivy.components.ReleaseReadback RUNTIME 1 BYTES SHA256 FRESH_DIR`.
Compare the certificate with the reviewed pin before installation.

### Platform input experiment

Use Python 3.13, JDK 17+, ASM 9.8 and a licensed local AAPT2. Each row of
builder/probe/sources.tsv identifies a Gitiles signature file. Cache the
base64-decoded response under its SHA-256. Obtain
[android-all](https://repo.maven.apache.org/maven2/org/robolectric/android-all/16-robolectric-13921718-2/)
and the Termux OpenJDK 17.0.21.1 jmods listed in `builder/probe/jmods.tsv`.
Cache `supplements.tsv` by SHA-256 too. Decode Gitiles responses, extract
java.base.jmod from the pinned Termux 21 package and keep Maven jars intact.
NumericShaper.java is also present byte-for-byte in the locked JDK 17 source.
Run
`python3 builder/probe/platform_probe.py CACHE ANDROID_ALL JMOD_DIR ASM_JAR AAPT2 FRESH_DIR`.
Compile `Surface.kt` with Kotlin `-no-jdk`, the generated jar and stdlib.
For local comparison only, run
`python3 builder/probe/compare.py PUBLIC_API_TXT PROBE_JAR ASM_JAR LOCAL_ANDROID_JAR`.
Use the decoded AOSP android-16.0.0_r4 public API 36 text. Neither reference
is a generator input. The comparison rejects member differences even with exact
public type coverage. Overrides, inherited members and erased bounds require
separate review. A match would not establish redistribution rights.

Do not publish the probe. Keep OpenJDK source, exception notices, patches and
build scripts with the corresponding versions. Check third-party contents of
legacy jars and resources, and provide the applicable libiconv replacement or
relink materials before approving distribution.

The local comparison resolves fields and methods through the public hierarchy
and reports bridge, access and constant differences separately. It retains
the raw descriptor gate. Resolution does not prove dispatch or generic ABI
compatibility. Review exclusions against each new source lock.

To stage local review materials, run
`python3 builder/source_kit.py stage SOURCES D8_JAR VIVY_CHECKOUT NEW_ZIP`.
To substitute an arm64 libiconv build in the pinned unsigned compiler kit,
run `python3 builder/source_kit.py replace KIT_ZIP LIBICONV_SO NEW_KIT_ZIP`.
This does not sign an APK, alter host trust or test a replacement on Android.

Use `--binary` on the platform probe for the separate JVM surface including
the package-private FlaggedApi annotation and NetworkSpecifier overrides.
Run the source and binary checks independently. Neither result authorizes
distribution. For a local compiler comparison, compile NetworkSurface.java
with javac -source 8 -target 8 -bootclasspath using each input separately.
Compare the class files, and verify external access to FlaggedApi is denied.

Run `python3 builder/library_inputs.py KIT_ZIP MAVEN_CACHE --notices KOTLIN_ZIP NEW_ZIP`
with the [JetBrains compiler release](https://github.com/JetBrains/kotlin/releases/tag/v2.2.21).
This locks class and version-marker identities, extracts embedded notices
and includes compiler licensing materials. It does not cover compiled
Android resources, native code, source rights or generated DEX files.

For an isolated arm64 developer test, run `sh bench/iconv/build.sh ARCHIVE NDK_BIN`
in a fresh directory with absolute paths. Substitute the resulting library
with source_kit.py. In the extracted test kit, restore compiler jar names,
place the launcher at jre/bin/java, provide the binary probe jar, Surface.kt
and NetworkSurface.java. Build Check.jar with JDK 17 and Premain-Class Check.
Run `sh compile.sh DIRECTORY` in that isolated environment. Check verifies
the loaded library path in the current JVM before Kotlin compilation.

### Device SDK trial

Run `python3 builder/device_platform.py KIT.zip REVIEWED_SHA256 NEW_ASSETS` on a
local, reviewed kit after libiconv replacement. Include all three staged assets
in the signed trial builder. The Android 36 r02 platform is excluded. The host
checks the signed marker, displays Google's pinned terms and retrieves the
original platform from Google only on acceptance. Never ship that cache.
Run `python3 builder/test_device_platform.py`. The filter covers platform
packaging only. It does not clear the other inputs for publication.

For runtime attribution, run the offline export with both Gradle init scripts
`services/mobile-builder/kit.gradle` and `builder/runtime_inputs.gradle`,
tasks `inventoryBuilderRuntime exportMobileKit` and a fresh absolute
`VIVY_RUNTIME_INPUTS` JSON path. Keep that file private. Run
`python3 builder/runtime_inputs.py JSON UNCOMPRESSED_KIT_ZIP VIVY_KIT NEW_NOTICES_ZIP`.
This checks the runtime lock separately from API jars. Compiler-generated classes
require an exact rebuilt DEX match, the synthetic flag and a known owner.
The resulting POM and notice inventory supplements the compiler materials.

#!/bin/sh
# Clean build directory, official libiconv source and an NDK LLVM bin directory.
set -eu
source_file=$1
ndk=$2
test "$(shasum -a 256 "$source_file" | cut -d' ' -f1)" = 9a06844846d664d7122161700c10a64480d7c7bcead3091925a785b38c91edab
test ! -e libiconv-1.19.1
tar xf "$source_file"
cd libiconv-1.19.1
export PATH="$ndk:$PATH"
export CC="$ndk/aarch64-linux-android28-clang" AR="$ndk/llvm-ar" RANLIB="$ndk/llvm-ranlib" STRIP="$ndk/llvm-strip"
LDFLAGS="-Wl,-z,max-page-size=16384" ./configure --host=aarch64-linux-android \
    --prefix=/data/data/com.termux/files/usr --enable-extra-encodings --disable-static
make -j3
test -f lib/.libs/libiconv.so
